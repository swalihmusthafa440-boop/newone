"""Views for Shop Owner Delivery Settings, Policies, Cancellations, and Refunds."""

from decimal import Decimal, InvalidOperation
from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from auth_api.models import Store, UserRole
from auth_api.store_permissions import get_owned_store
from .models import (
    Order,
    OrderCancellation,
    PolicyDocument,
    RefundRequest,
    StoreDeliverySettings,
)
from .policy_defaults import DEFAULT_POLICIES
from .serializers import (
    OrderCancellationSerializer,
    OrderDetailSerializer,
    PolicyDocumentSerializer,
    RefundRequestSerializer,
    StoreDeliverySettingsSerializer,
)


def is_platform_admin(user):
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    return UserRole.objects.filter(user=user, role='admin').exists()


def _ensure_default_policies():
    for slug, payload in DEFAULT_POLICIES.items():
        PolicyDocument.objects.get_or_create(
            slug=slug,
            defaults={
                'title': payload['title'],
                'sections': payload['sections'],
            },
        )


def _restore_order_stock(order):
    for item in order.items.select_related('product').all():
        if item.product:
            item.product.stock += item.quantity
            item.product.save(update_fields=['stock'])


class ShopDeliverySettingsView(APIView):
    """Shop Owner endpoint to view and update their own store's delivery settings."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        store = get_owned_store(request.user)
        if store is None:
            return Response(
                {'detail': 'No store assigned to this account.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        settings_obj = StoreDeliverySettings.get_or_create_for_store(store)
        serializer = StoreDeliverySettingsSerializer(settings_obj)
        return Response(serializer.data)

    def patch(self, request):
        store = get_owned_store(request.user)
        if store is None:
            return Response(
                {'detail': 'No store assigned to this account.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        settings_obj = StoreDeliverySettings.get_or_create_for_store(store)
        serializer = StoreDeliverySettingsSerializer(
            settings_obj, data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class AdminAllStoresDeliverySettingsView(APIView):
    """Platform Admin endpoint to inspect all shops' delivery configurations."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not is_platform_admin(request.user):
            raise PermissionDenied('Platform admin access required.')

        stores = Store.objects.all().order_by('id')
        result = []
        for store in stores:
            settings_obj = StoreDeliverySettings.get_or_create_for_store(store)
            result.append(StoreDeliverySettingsSerializer(settings_obj).data)
        return Response(result)


class OrderCancelView(APIView):
    """Initiate order cancellation or cancellation request with full audit trail."""

    permission_classes = [IsAuthenticated]

    def post(self, request, order_id):
        try:
            order = (
                Order.objects
                .select_related('store', 'user')
                .prefetch_related('items__product', 'cancellations')
                .get(pk=order_id)
            )
        except Order.DoesNotExist:
            return Response({'error': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        reason = (request.data.get('reason') or '').strip()
        if not reason:
            return Response(
                {'error': 'Please provide a cancellation reason.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = request.user
        admin_user = is_platform_admin(user)
        owned_store = None
        if not admin_user and user.is_staff:
            try:
                owned_store = get_owned_store(user)
            except PermissionDenied:
                owned_store = None

        is_shop_owner_of_order = bool(owned_store and order.store_id == owned_store.id)
        is_customer_of_order = bool(order.user_id == user.id)

        if not (admin_user or is_shop_owner_of_order or is_customer_of_order):
            return Response(
                {'error': 'You do not have permission to cancel this order.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        if order.status == 'cancelled':
            return Response(
                {'error': 'Order is already cancelled.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if order.status in ('shipped', 'delivered'):
            return Response(
                {'error': 'Dispatched or delivered orders are not eligible for ordinary cancellation.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Shop owner or platform admin cancelling pending/confirmed order directly
        if admin_user or is_shop_owner_of_order:
            role = 'admin' if admin_user else 'shop_owner'
            with transaction.atomic():
                order.status = 'cancelled'
                order.save(update_fields=['status', 'updated_at'])
                _restore_order_stock(order)
                cancellation = OrderCancellation.objects.create(
                    order=order,
                    initiated_by=user,
                    initiator_role=role,
                    reason=reason,
                    status='completed',
                    reviewed_by=user,
                    reviewed_at=timezone.now(),
                )
            return Response({
                'detail': f'Order #{order.id} cancelled.',
                'cancellation': OrderCancellationSerializer(cancellation).data,
                'order': OrderDetailSerializer(order).data,
            })

        # Customer cancellation rules
        if order.status == 'pending':
            with transaction.atomic():
                order.status = 'cancelled'
                order.save(update_fields=['status', 'updated_at'])
                _restore_order_stock(order)
                cancellation = OrderCancellation.objects.create(
                    order=order,
                    initiated_by=user,
                    initiator_role='customer',
                    reason=reason,
                    status='completed',
                    reviewed_by=user,
                    reviewed_at=timezone.now(),
                )
            return Response({
                'detail': f'Order #{order.id} cancelled.',
                'cancellation': OrderCancellationSerializer(cancellation).data,
                'order': OrderDetailSerializer(order).data,
            })

        # Order is 'confirmed' (processing started)
        store_settings = (
            StoreDeliverySettings.get_or_create_for_store(order.store)
            if order.store
            else None
        )
        if not store_settings or not store_settings.allow_cancellation_after_confirmation:
            return Response(
                {'error': 'Order processing has already started and this shop does not allow cancellation after confirmation.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if order.cancellations.filter(status='requested').exists():
            return Response(
                {'error': 'A cancellation request is already pending review for this order.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        cancellation = OrderCancellation.objects.create(
            order=order,
            initiated_by=user,
            initiator_role='customer',
            reason=reason,
            status='requested',
        )
        return Response({
            'detail': f'Cancellation request submitted for Order #{order.id}.',
            'cancellation': OrderCancellationSerializer(cancellation).data,
            'order': OrderDetailSerializer(order).data,
        }, status=status.HTTP_201_CREATED)


class OrderCancellationListView(APIView):
    """List cancellation records for Shop Owner (own store) or Platform Admin."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        qs = OrderCancellation.objects.select_related(
            'order', 'order__store', 'initiated_by', 'reviewed_by'
        ).order_by('-created_at')

        if is_platform_admin(user):
            return Response(OrderCancellationSerializer(qs, many=True).data)

        if user.is_staff:
            store = get_owned_store(user)
            return Response(OrderCancellationSerializer(qs.filter(order__store=store), many=True).data)

        return Response(OrderCancellationSerializer(qs.filter(order__user=user), many=True).data)


class OrderCancellationReviewView(APIView):
    """Shop Owner / Admin review of a pending cancellation request."""

    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        try:
            cancellation = OrderCancellation.objects.select_related(
                'order', 'order__store'
            ).get(pk=pk)
        except OrderCancellation.DoesNotExist:
            return Response({'error': 'Cancellation record not found.'}, status=status.HTTP_404_NOT_FOUND)

        user = request.user
        if not is_platform_admin(user):
            if not user.is_staff:
                return Response({'error': 'Permission denied.'}, status=status.HTTP_403_FORBIDDEN)
            store = get_owned_store(user)
            if cancellation.order.store_id != store.id:
                return Response({'error': 'Permission denied for this store.'}, status=status.HTTP_403_FORBIDDEN)

        if cancellation.status != 'requested':
            return Response(
                {'error': 'Only pending cancellation requests can be reviewed.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        decision = (request.data.get('decision') or '').strip().lower()
        review_note = (request.data.get('review_note') or '').strip()

        if decision not in ('approved', 'rejected'):
            return Response(
                {'error': "Decision must be 'approved' or 'rejected'."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            cancellation.status = decision
            cancellation.review_note = review_note
            cancellation.reviewed_by = user
            cancellation.reviewed_at = timezone.now()
            cancellation.save(update_fields=['status', 'review_note', 'reviewed_by', 'reviewed_at'])

            if decision == 'approved' and cancellation.order.status != 'cancelled':
                cancellation.order.status = 'cancelled'
                cancellation.order.save(update_fields=['status', 'updated_at'])
                _restore_order_stock(cancellation.order)

        return Response(OrderCancellationSerializer(cancellation).data)


class RefundRequestListCreateView(APIView):
    """List or create refund requests."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        qs = RefundRequest.objects.select_related(
            'order', 'order__store', 'requested_by', 'processed_by'
        ).order_by('-created_at')

        if is_platform_admin(user):
            return Response(RefundRequestSerializer(qs, many=True).data)

        if user.is_staff:
            store = get_owned_store(user)
            return Response(RefundRequestSerializer(qs.filter(order__store=store), many=True).data)

        return Response(RefundRequestSerializer(qs.filter(order__user=user), many=True).data)

    def post(self, request):
        order_id = request.data.get('order')
        reason_category = request.data.get('reason_category')
        description = (request.data.get('description') or '').strip()
        raw_amount = request.data.get('amount')

        if not order_id:
            return Response({'error': 'Order ID is required.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            order = Order.objects.select_related('store').get(pk=order_id)
        except Order.DoesNotExist:
            return Response({'error': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        if order.user_id != request.user.id and not is_platform_admin(request.user):
            return Response(
                {'error': 'You can only request refunds for your own orders.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        if reason_category not in dict(RefundRequest.REASON_CHOICES):
            return Response({'error': 'Invalid refund reason category.'}, status=status.HTTP_400_BAD_REQUEST)

        if not description:
            return Response({'error': 'Please describe the refund issue.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            amount = Decimal(str(raw_amount if raw_amount is not None else order.total_amount)).quantize(Decimal('0.01'))
        except (InvalidOperation, TypeError, ValueError):
            return Response({'error': 'Invalid refund amount.'}, status=status.HTTP_400_BAD_REQUEST)

        if amount <= 0 or amount > order.total_amount:
            return Response(
                {'error': 'Refund amount must be greater than 0 and cannot exceed the order total.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        refund = RefundRequest.objects.create(
            order=order,
            requested_by=request.user,
            reason_category=reason_category,
            description=description,
            amount=amount,
            payment_method=order.payment_method,
            status='pending',
        )
        return Response(RefundRequestSerializer(refund).data, status=status.HTTP_201_CREATED)


class RefundRequestManageView(APIView):
    """Authorized Admin or Shop Owner (own store) manages refund status."""

    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        try:
            refund = RefundRequest.objects.select_related('order', 'order__store').get(pk=pk)
        except RefundRequest.DoesNotExist:
            return Response({'error': 'Refund request not found.'}, status=status.HTTP_404_NOT_FOUND)

        user = request.user
        if not is_platform_admin(user):
            if not user.is_staff:
                return Response({'error': 'Permission denied.'}, status=status.HTTP_403_FORBIDDEN)
            store = get_owned_store(user)
            if refund.order.store_id != store.id:
                return Response({'error': 'Permission denied for this store.'}, status=status.HTTP_403_FORBIDDEN)

        new_status = request.data.get('status')
        if new_status not in dict(RefundRequest.STATUS_CHOICES):
            return Response({'error': 'Invalid refund status.'}, status=status.HTTP_400_BAD_REQUEST)

        admin_note = request.data.get('admin_note', refund.admin_note)
        refund.status = new_status
        refund.admin_note = str(admin_note or '').strip()
        refund.processed_by = user
        refund.processed_at = timezone.now()
        refund.save(update_fields=['status', 'admin_note', 'processed_by', 'processed_at', 'updated_at'])

        return Response(RefundRequestSerializer(refund).data)


class PolicyListView(APIView):
    """Public list of editable policies."""

    permission_classes = [AllowAny]

    def get(self, request):
        _ensure_default_policies()
        policies = PolicyDocument.objects.all().order_by('slug')
        return Response(PolicyDocumentSerializer(policies, many=True).data)


class PolicyDetailView(APIView):
    """Public read and Admin-only update for a policy document."""

    def get_permissions(self):
        if self.request.method == 'GET':
            return [AllowAny()]
        return [IsAuthenticated()]

    def get(self, request, slug):
        _ensure_default_policies()
        policy = PolicyDocument.objects.filter(slug=slug).first()
        if policy is None:
            return Response({'error': 'Policy not found.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(PolicyDocumentSerializer(policy).data)

    def patch(self, request, slug):
        if not is_platform_admin(request.user):
            return Response(
                {'error': 'Only platform administrators can update policies.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        _ensure_default_policies()
        policy = PolicyDocument.objects.filter(slug=slug).first()
        if policy is None:
            return Response({'error': 'Policy not found.'}, status=status.HTTP_404_NOT_FOUND)

        serializer = PolicyDocumentSerializer(policy, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save(updated_by=request.user)
        return Response(serializer.data)
