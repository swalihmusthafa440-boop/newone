import logging
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, AllowAny, IsAdminUser
from rest_framework.exceptions import PermissionDenied
from decimal import Decimal
from django.utils import timezone
from .models import Address, Order, Coupon, OrderCancellation, StoreDeliverySettings
from .serializers import AddressSerializer, OrderCreateSerializer, OrderDetailSerializer, CouponSerializer
from django.db import transaction
from whatsapp.services import send_order_notification
from auth_api.store_permissions import get_owned_store
from .models import Notification
from rest_framework.views import APIView
from .models import PushSubscription
from .push import send_push_notification
from products.models import Product
from .delivery_service import DeliveryError, calculate_delivery_quote

logger = logging.getLogger(__name__)


@api_view(['POST'])
@permission_classes([AllowAny])
def delivery_charge_preview(request):
    latitude = request.data.get('latitude')
    longitude = request.data.get('longitude')
    items_payload = request.data.get('items')
    product_ids = request.data.get('product_ids')

    if latitude is None or longitude is None:
        return Response(
            {'error': 'Customer location is required.'},
            status=400
        )

    # Support items=[{product_id, quantity}] (authoritative) or legacy product_ids
    qty_by_id = {}
    if isinstance(items_payload, list) and items_payload:
        for entry in items_payload:
            if not isinstance(entry, dict) or 'product_id' not in entry:
                return Response({'error': 'Invalid items payload.'}, status=400)
            try:
                pid = int(entry['product_id'])
                qty = int(entry.get('quantity', 1))
                if qty <= 0:
                    return Response({'error': 'Item quantity must be greater than zero.'}, status=400)
                qty_by_id[pid] = qty_by_id.get(pid, 0) + qty
            except (TypeError, ValueError):
                return Response({'error': 'Invalid item ID or quantity.'}, status=400)
    elif isinstance(product_ids, list) and product_ids:
        for pid in product_ids:
            try:
                ipid = int(pid)
                qty_by_id[ipid] = qty_by_id.get(ipid, 0) + 1
            except (TypeError, ValueError):
                return Response({'error': 'Invalid product ID.'}, status=400)
    else:
        return Response(
            {'error': 'Cart items are required.'},
            status=400
        )

    products = list(
        Product.objects.filter(
            id__in=list(qty_by_id.keys()),
            is_active=True
        ).select_related('store')
    )

    if len(products) != len(qty_by_id):
        return Response(
            {'error': 'One or more products are unavailable.'},
            status=400
        )

    stores = {p.store_id for p in products}
    if None in stores or len(stores) != 1:
        return Response(
            {'error': 'Products must belong to one store.'},
            status=400
        )

    store = products[0].store
    product_subtotal = sum(
        Decimal(str(p.price)) * qty_by_id[p.id]
        for p in products
    ).quantize(Decimal('0.01'))

    try:
        quote = calculate_delivery_quote(
            store=store,
            product_subtotal=product_subtotal,
            customer_lat=latitude,
            customer_lng=longitude,
        )
    except DeliveryError as exc:
        return Response(
            {
                'error': exc.message,
                'code': exc.code,
                'distance_meters': exc.distance_meters,
            },
            status=400,
        )

    return Response({
        'eligible': True,
        'product_subtotal': str(product_subtotal),
        'distance_meters': quote['distance_meters'],
        'distance_km': quote['distance_km'],
        'delivery_charge': str(quote['delivery_charge']),
        'base_delivery_charge': str(quote['base_delivery_charge']),
        'free_delivery_discount': str(quote['free_delivery_discount']),
        'free_delivery_reason': quote['free_delivery_reason'],
        'delivery_mode': quote['delivery_mode'],
    })



class AddressListCreateView(generics.ListCreateAPIView):
    serializer_class = AddressSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Address.objects.filter(
            user=self.request.user,
            is_saved=True
        ).order_by('-created_at')

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())

        serializer = self.get_serializer(queryset, many=True)

        unique_addresses = []
        seen = set()

        for address in serializer.data:
            key = (
                (address.get('address_line1') or '').strip().lower(),
                (address.get('state') or '').strip().lower(),
                round(float(address['latitude']), 4)
                    if address.get('latitude') is not None else None,
                round(float(address['longitude']), 4)
                    if address.get('longitude') is not None else None,
            )

            if key not in seen:
                seen.add(key)
                unique_addresses.append(address)

        return Response(unique_addresses)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class AddressDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = AddressSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Address.objects.filter(user=self.request.user)


class OrderListCreateView(generics.ListCreateAPIView):
    def get_permissions(self):
        if self.request.method == 'GET':
            return [IsAuthenticated()]
        return [AllowAny()]

    def get_queryset(self):
        user = self.request.user

        queryset = Order.objects.select_related(
            "address", "coupon", "store", "store__delivery_settings"
        ).prefetch_related(
            "items__product", "cancellations", "refunds"
        ).order_by("-created_at")

        if not user.is_authenticated:
            return Order.objects.none()

        # Platform superuser can view every store's orders
        if user.is_superuser:
            return queryset

        # Store admin can view only their own store's orders
        if user.is_staff:
            store = get_owned_store(user)
            return queryset.filter(store=store)

        # Customers can view only their own orders
        return queryset.filter(user=user)


    def get_serializer_class(self):
        if self.request.method == 'POST':
            return OrderCreateSerializer
        return OrderDetailSerializer

    def create(self, request, *args, **kwargs):
        serializer = OrderCreateSerializer(
            data=request.data,
            context={"request": request},
        )
    
        serializer.is_valid(raise_exception=True)
        order = serializer.save()
    
        # Order database-ൽ commit ചെയ്തശേഷം notification അയയ്ക്കുക.
        transaction.on_commit(
            lambda order_id=order.pk:
                self._send_whatsapp_for_order(order_id)
        )
    
        result = OrderDetailSerializer(order)
    
        return Response(
            result.data,
            status=status.HTTP_201_CREATED,
        )
    
    
    @staticmethod
    def _send_whatsapp_for_order(order_id):
        try:
            order = (
                Order.objects
                .select_related("address", "user")
                .prefetch_related("items__product")
                .get(pk=order_id)
            )
    
            send_order_notification(order)
    
        except Exception:
            logger.exception(
                "WhatsApp notification failed for order %s",
                order_id,
            )

class OrderDetailView(generics.RetrieveUpdateAPIView):
    def get_queryset(self):
        user = self.request.user
    
        queryset = Order.objects.select_related(
            "address", "coupon", "store", "store__delivery_settings"
        ).prefetch_related(
            "items__product", "cancellations", "refunds"
        )
    
        if not user.is_authenticated:
            return queryset.none()
    
        if user.is_superuser:
            return queryset
    
        if user.is_staff:
            store = get_owned_store(user)
            return queryset.filter(store=store)
    
        return queryset.filter(user=user)
    def get_serializer_class(self):
        return OrderDetailSerializer

    def get_permissions(self):
        if self.request.method in ['PATCH', 'PUT']:
            return [IsAuthenticated()]
        return [AllowAny()]

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        # Enforce strict customer privacy:
        # If the order is linked to a customer user, only that customer or staff can view it.
        if instance.user:
            if not request.user.is_authenticated:
                raise PermissionDenied('Please log in to view your order details.')
            if not request.user.is_staff and instance.user != request.user:
                raise PermissionDenied('You do not have permission to view this order.')
        return Response(OrderDetailSerializer(instance).data)

    def partial_update(self, request, *args, **kwargs):
        instance = self.get_object()
        new_status = request.data.get('status')
        if not new_status or new_status not in dict(Order.STATUS_CHOICES):
            return Response({'error': 'Invalid status choice.'}, status=400)



        # Admin / staff can update to any status
        if request.user.is_staff:
            old_status = instance.status

            instance.status = new_status
            instance.save()

            # Notify customer only when order becomes confirmed
            if (
                old_status != 'confirmed'
                and new_status == 'confirmed'
                and instance.user
            ):
                Notification.objects.create(
                    user=instance.user,
                    order=instance,
                    title='Order Confirmed',
                    message=f'Your #{instance.id} order is confirmed.'
                )

                send_push_notification(
                    user=instance.user,
                    title='Order Confirmed',
                    body=f'Your #{instance.id} order has been confirmed.',
                    url='/orders'
                )

            return Response(OrderDetailSerializer(instance).data)



        # Customer can cancel their own pending order
        if instance.user == request.user and instance.status == 'pending' and new_status == 'cancelled':
            reason = (request.data.get('reason') or 'Cancelled by customer before processing').strip()
            with transaction.atomic():
                instance.status = 'cancelled'
                instance.save(update_fields=['status', 'updated_at'])
                for item in instance.items.select_related('product').all():
                    if item.product:
                        item.product.stock += item.quantity
                        item.product.save(update_fields=['stock'])
                OrderCancellation.objects.create(
                    order=instance,
                    initiated_by=request.user,
                    initiator_role='customer',
                    reason=reason,
                    status='completed',
                    reviewed_by=request.user,
                    reviewed_at=timezone.now(),
                )
            return Response(OrderDetailSerializer(instance).data)

        return Response({'error': 'You do not have permission to update this order status.'}, status=403)


@api_view(['POST'])
@permission_classes([AllowAny])
def validate_coupon(request):
    code = request.data.get('code', '').strip().upper()
    order_amount = request.data.get('order_amount', 0)
    try:
        order_amount_num = float(order_amount or 0)
    except (ValueError, TypeError):
        order_amount_num = 0.0

    if not code:
        return Response({'error': 'Coupon code is required'}, status=400)
    
    try:
        coupon = Coupon.objects.get(code=code)

        if not request.user.is_authenticated:
            return Response(
                {'error': 'Please log in to use a coupon.'},
                status=400
            )

        already_used = Order.objects.filter(
            user=request.user,
            coupon=coupon
        ).exists()

        if already_used:
            return Response(
                {'error': 'You have already used this coupon.'},
                status=400
            )

        valid, msg = coupon.is_valid_for_amount(order_amount)

        if not valid:
            return Response({'error': msg}, status=400)

        return Response(CouponSerializer(coupon).data)

    except Coupon.DoesNotExist:
        return Response(
            {'error': 'Invalid or expired coupon code'},
            status=400
        )
    
    
class NotificationListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        notifications = Notification.objects.filter(
            user=request.user
        )

        data = [
            {
                'id': n.id,
                'order_id': n.order_id,
                'title': n.title,
                'message': n.message,
                'is_read': n.is_read,
                'created_at': n.created_at,
            }
            for n in notifications
        ]

        unread_count = notifications.filter(is_read=False).count()

        return Response({
            'notifications': data,
            'unread_count': unread_count
        })


class NotificationReadView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        try:
            notification = Notification.objects.get(
                pk=pk,
                user=request.user
            )
        except Notification.DoesNotExist:
            return Response(
                {'error': 'Notification not found'},
                status=404
            )

        notification.is_read = True
        notification.save(update_fields=['is_read'])

        return Response({'message': 'Notification marked as read'})


class PushSubscriptionView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        subscription = request.data

        endpoint = subscription.get('endpoint')
        keys = subscription.get('keys', {})

        p256dh = keys.get('p256dh')
        auth = keys.get('auth')

        if not endpoint or not p256dh or not auth:
            return Response(
                {'error': 'Invalid subscription data'},
                status=400
            )

        PushSubscription.objects.update_or_create(
            endpoint=endpoint,
            defaults={
                'user': request.user,
                'p256dh': p256dh,
                'auth': auth,
            }
        )

        return Response({'message': 'Subscription saved successfully'})