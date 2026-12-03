from rest_framework import serializers
from django.db import transaction
from .models import (
    Address,
    Order,
    OrderItem,
    Coupon,
    StoreDeliverySettings,
    OrderCancellation,
    RefundRequest,
    PolicyDocument,
)
from .delivery_service import DeliveryError, calculate_delivery_quote
from products.models import Product
from decimal import Decimal


class CouponSerializer(serializers.ModelSerializer):
    class Meta:
        model = Coupon
        fields = ['id', 'code', 'description', 'discount_type', 'discount_value', 'min_order_amount']


class AddressSerializer(serializers.ModelSerializer):
    class Meta:
        model = Address
        fields = ['id', 'name', 'phone', 'address_line1','state', 'is_saved','latitude','longitude', 'created_at']


class OrderItemSerializer(serializers.ModelSerializer):
    product_name = serializers.SerializerMethodField()
    subtotal = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = OrderItem
        fields = ['id', 'product', 'product_name', 'quantity', 'unit_price', 'subtotal']

    def get_product_name(self, obj):
        return obj.product_name or (obj.product.name if obj.product else 'Item')


class OrderCreateSerializer(serializers.ModelSerializer):
    items = serializers.ListField(child=serializers.DictField(), write_only=True)
    address_data = AddressSerializer(write_only=True, required=False)
    address_id = serializers.IntegerField(write_only=True, required=False)
    coupon_code = serializers.CharField(write_only=True, required=False, allow_blank=True, allow_null=True)
    phone = serializers.CharField(required=False, allow_blank=True)

    class Meta:
        model = Order
        fields = [
            'id', 'address_data', 'address_id', 'payment_method', 'notes',
            'items', 'total_amount', 'status', 'created_at', 'coupon_code',
            'discount_amount', 'phone', 'delivery_charge', 'delivery_distance_meters',
            'product_subtotal', 'free_delivery_discount', 'delivery_mode_snapshot',
            'notification_email',
        ]
        read_only_fields = [
            'id', 'status', 'created_at', 'total_amount', 'discount_amount',
            'delivery_charge', 'delivery_distance_meters', 'product_subtotal',
            'free_delivery_discount', 'delivery_mode_snapshot',
        ]

    def validate_items(self, value):
        if not value or not isinstance(value, list) or len(value) == 0:
            raise serializers.ValidationError('Order must contain at least one item.')
        for item in value:
            if not isinstance(item, dict) or 'product_id' not in item or 'quantity' not in item:
                raise serializers.ValidationError('Each item must contain product_id and quantity.')
            try:
                qty = int(item['quantity'])
                if qty <= 0:
                    raise serializers.ValidationError('Quantity must be greater than 0.')
            except (ValueError, TypeError):
                raise serializers.ValidationError('Invalid quantity value.')
        return value

    @transaction.atomic
    def create(self, validated_data):
        items_data = validated_data.pop('items')
        address_data = validated_data.pop('address_data', None)
        address_id = validated_data.pop('address_id', None)
        coupon_code = validated_data.pop('coupon_code', None)
        # Remove total_amount and discount_amount from client input to prevent manipulation
        validated_data.pop('total_amount', None)
        validated_data.pop('discount_amount', None)

        request = self.context.get('request')
        user = request.user if request and request.user.is_authenticated else None


        if address_data:
            address_data = dict(address_data)

            if user:
                address_data['user'] = user

            # Reuse the selected customer's saved address when possible.
            address_id_from_data = address_data.pop('id', None)

            if user and address_id_from_data:
                try:
                    address = Address.objects.get(
                        id=address_id_from_data,
                        user=user
                    )
                except Address.DoesNotExist:
                    raise serializers.ValidationError({
                        'address_data': 'Selected address does not exist or access is denied.'
                    })

                for field, value in address_data.items():
                    setattr(address, field, value)

                address.save()
            else:
                if user and address_data.get('is_saved', False):
                    from django.db.models import Q
            
                    address_line = (address_data.get('address_line1') or '').strip()
                    state = (address_data.get('state') or '').strip()
            
                    existing_addresses = Address.objects.filter(
                        user=user,
                        is_saved=True,
                        address_line1__iexact=address_line,
                        state__iexact=state
                    ).order_by('-created_at')
            
                    # Same address and approximately same map location
                    address = None
            
                    new_lat = address_data.get('latitude')
                    new_lng = address_data.get('longitude')
            
                    for old_address in existing_addresses:
                        same_location = (
                            new_lat is not None
                            and new_lng is not None
                            and old_address.latitude is not None
                            and old_address.longitude is not None
                            and round(float(old_address.latitude), 4) == round(float(new_lat), 4)
                            and round(float(old_address.longitude), 4) == round(float(new_lng), 4)
                        )
            
                        if same_location:
                            address = old_address
                            break
                        
                    if address is None:
                        address = Address.objects.create(**address_data)
                else:
                    address = Address.objects.create(**address_data)
                
            validated_data['phone'] = (
                validated_data.get('phone') or address.phone
            )

        elif address_id:
            try:
                if user and not user.is_staff:
                    address = Address.objects.get(
                        id=address_id,
                        user=user
                    )
                else:
                    address = Address.objects.get(id=address_id)

            except Address.DoesNotExist:
                raise serializers.ValidationError({
                    'address_id': 'Selected address does not exist or access is denied.'
                })

            validated_data['phone'] = (
                validated_data.get('phone') or address.phone
            )

        else:
            raise serializers.ValidationError(
                'Either address_data or address_id is required.'
            )

        # Validate items and calculate authoritative subtotal
        subtotal = 0.0
        items_to_create = []
        for item in items_data:
            try:
                product = Product.objects.select_for_update().get(id=item['product_id'])
            except Product.DoesNotExist:
                raise serializers.ValidationError({'items': f"Product ID {item['product_id']} not found."})

            if not product.is_active:
                raise serializers.ValidationError({'items': f"Product '{product.name}' is currently unavailable."})

            qty = int(item['quantity'])
            if qty <= 0:
                raise serializers.ValidationError({'items': 'Item quantity must be greater than zero.'})

            if product.stock < qty:
                raise serializers.ValidationError({'items': f"Insufficient stock for '{product.name}'. Available: {product.stock}."})

            unit_price = float(product.price)
            subtotal += unit_price * qty
            items_to_create.append((product, qty, product.price))

        # Assign the order to the store that owns its products
        stores = [product.store for product, qty, price in items_to_create]

        if any(store is None for store in stores):
            raise serializers.ValidationError({
                "store": "One or more products have no assigned store."
            })

        store_ids = {store.id for store in stores}

        if len(store_ids) != 1:
            raise serializers.ValidationError({
                "store": "Please order products from one store at a time."
            })

        store = stores[0]
        
        # Validate coupon and enforce one use per account
        coupon_obj = None
        discount_amount = 0.0

        if coupon_code:
            if not user:
                raise serializers.ValidationError({
                    'coupon_code': 'Please log in to use a coupon.'
                })

            try:
                coupon_candidate = Coupon.objects.select_for_update().get(
                    code=coupon_code.strip().upper()
                )
            except Coupon.DoesNotExist:
                raise serializers.ValidationError({
                    'coupon_code': 'Invalid coupon code.'
                })

            # Prevent the same account from using this coupon again
            already_used = Order.objects.filter(
                user=user,
                coupon=coupon_candidate
            ).exists()

            if already_used:
                raise serializers.ValidationError({
                    'coupon_code': 'You have already used this coupon.'
                })

            valid, msg = coupon_candidate.is_valid_for_amount(subtotal)

            if not valid:
                raise serializers.ValidationError({
                    'coupon_code': msg
                })

            coupon_obj = coupon_candidate

            if coupon_obj.discount_type == 'percent':
                discount_amount = round(
                    subtotal * float(coupon_obj.discount_value) / 100.0,
                    2
                )
            else:
                discount_amount = min(
                    float(coupon_obj.discount_value),
                    subtotal
                )

        final_total = max(0.0, round(subtotal - discount_amount, 2))

        # Check shop and customer locations and calculate authoritative delivery quote
        product_subtotal_dec = Decimal(str(round(subtotal, 2))).quantize(Decimal('0.01'))

        try:
            delivery_quote = calculate_delivery_quote(
                store=store,
                product_subtotal=product_subtotal_dec,
                customer_lat=address.latitude,
                customer_lng=address.longitude,
            )
        except DeliveryError as exc:
            raise serializers.ValidationError({
                'delivery': exc.message,
                'code': exc.code,
            })

        delivery_distance_meters = delivery_quote['distance_meters']
        delivery_charge = delivery_quote['delivery_charge']
        free_delivery_discount = delivery_quote['free_delivery_discount']
        final_total = (
            Decimal(str(max(0, round(subtotal - discount_amount, 2))))
            + delivery_charge
        ).quantize(Decimal('0.01'))

        order = Order.objects.create(
            address=address,
            user=user,
            store=store,
            coupon=coupon_obj,
            discount_amount=Decimal(str(discount_amount)).quantize(Decimal('0.01')),
            product_subtotal=product_subtotal_dec,
            delivery_charge=delivery_charge,
            delivery_distance_meters=delivery_distance_meters,
            free_delivery_discount=free_delivery_discount,
            delivery_mode_snapshot=delivery_quote['delivery_mode'],
            delivery_settings_snapshot=delivery_quote['settings_snapshot'],
            total_amount=final_total,
            **validated_data
        )

        for product, qty, unit_price in items_to_create:
            OrderItem.objects.create(
                order=order,
                product=product,
                product_name=product.name,
                quantity=qty,
                unit_price=unit_price,
            )
            product.stock = max(0, product.stock - qty)
            product.save(update_fields=['stock'])

        if coupon_obj:
            coupon_obj.uses += 1
            coupon_obj.save(update_fields=['uses'])

        return order


class OrderCancellationSerializer(serializers.ModelSerializer):
    initiated_by_username = serializers.CharField(source='initiated_by.username', read_only=True)
    reviewed_by_username = serializers.CharField(source='reviewed_by.username', read_only=True)

    class Meta:
        model = OrderCancellation
        fields = [
            'id', 'order', 'initiated_by', 'initiated_by_username',
            'initiator_role', 'reason', 'status', 'review_note',
            'reviewed_by', 'reviewed_by_username', 'reviewed_at', 'created_at',
        ]
        read_only_fields = [
            'id', 'order', 'initiated_by', 'initiator_role', 'status',
            'review_note', 'reviewed_by', 'reviewed_at', 'created_at',
        ]


class RefundRequestSerializer(serializers.ModelSerializer):
    requested_by_username = serializers.CharField(source='requested_by.username', read_only=True)
    processed_by_username = serializers.CharField(source='processed_by.username', read_only=True)
    order_total = serializers.DecimalField(source='order.total_amount', max_digits=12, decimal_places=2, read_only=True)
    store_name = serializers.CharField(source='order.store.name', read_only=True)

    class Meta:
        model = RefundRequest
        fields = [
            'id', 'order', 'order_total', 'store_name',
            'requested_by', 'requested_by_username',
            'reason_category', 'description', 'amount', 'payment_method',
            'status', 'admin_note', 'processed_by', 'processed_by_username',
            'processed_at', 'created_at', 'updated_at',
        ]
        read_only_fields = [
            'id', 'requested_by', 'payment_method', 'status', 'admin_note',
            'processed_by', 'processed_at', 'created_at', 'updated_at',
        ]


class StoreDeliverySettingsSerializer(serializers.ModelSerializer):
    store_id = serializers.IntegerField(source='store.id', read_only=True)
    store_name = serializers.CharField(source='store.name', read_only=True)
    store_latitude = serializers.DecimalField(
        source='store.latitude', max_digits=9, decimal_places=6, read_only=True
    )
    store_longitude = serializers.DecimalField(
        source='store.longitude', max_digits=9, decimal_places=6, read_only=True
    )

    class Meta:
        model = StoreDeliverySettings
        fields = [
            'id', 'store_id', 'store_name', 'store_latitude', 'store_longitude',
            'delivery_enabled', 'delivery_mode', 'fixed_delivery_charge',
            'delivery_slabs', 'free_delivery_enabled', 'free_delivery_distance_meters',
            'free_delivery_min_order_amount', 'minimum_order_amount',
            'distance_min_order_threshold_meters', 'distance_based_min_order_amount',
            'max_delivery_distance_meters', 'extra_charge_per_km_enabled',
            'extra_charge_per_km', 'allow_cancellation_after_confirmation',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'store_id', 'store_name', 'created_at', 'updated_at']

    def validate(self, attrs):
        non_negative_fields = [
            'fixed_delivery_charge',
            'free_delivery_min_order_amount',
            'minimum_order_amount',
            'distance_based_min_order_amount',
            'extra_charge_per_km',
        ]
        for field in non_negative_fields:
            if field in attrs and attrs[field] is not None and attrs[field] < 0:
                raise serializers.ValidationError({field: 'Amount cannot be negative.'})

        max_dist = attrs.get(
            'max_delivery_distance_meters',
            getattr(self.instance, 'max_delivery_distance_meters', 2500),
        )
        free_dist = attrs.get(
            'free_delivery_distance_meters',
            getattr(self.instance, 'free_delivery_distance_meters', 350),
        )
        if max_dist <= 0:
            raise serializers.ValidationError({
                'max_delivery_distance_meters': 'Maximum delivery distance must be greater than 0.'
            })
        if free_dist > max_dist:
            raise serializers.ValidationError({
                'free_delivery_distance_meters': 'Free delivery distance cannot exceed maximum delivery distance.'
            })

        if 'delivery_slabs' in attrs:
            slabs = attrs['delivery_slabs']
            if not isinstance(slabs, list) or len(slabs) == 0:
                raise serializers.ValidationError({
                    'delivery_slabs': 'At least one distance slab is required.'
                })
            cleaned = []
            seen_distances = set()
            for slab in slabs:
                if not isinstance(slab, dict):
                    raise serializers.ValidationError({'delivery_slabs': 'Invalid slab format.'})
                try:
                    d = int(slab['max_distance_meters'])
                    c = Decimal(str(slab['charge']))
                except (KeyError, ValueError, TypeError, ArithmeticError):
                    raise serializers.ValidationError({
                        'delivery_slabs': 'Each slab must include valid max_distance_meters and charge.'
                    })
                if d <= 0 or c < 0:
                    raise serializers.ValidationError({
                        'delivery_slabs': 'Slab distance must be > 0 and charge cannot be negative.'
                    })
                if d in seen_distances:
                    raise serializers.ValidationError({
                        'delivery_slabs': 'Duplicate slab max_distance_meters values are not allowed.'
                    })
                seen_distances.add(d)
                cleaned.append({
                    'max_distance_meters': d,
                    'charge': str(c.quantize(Decimal('0.01'))),
                })
            cleaned.sort(key=lambda x: x['max_distance_meters'])
            attrs['delivery_slabs'] = cleaned

        return attrs


class PolicyDocumentSerializer(serializers.ModelSerializer):
    updated_by_username = serializers.CharField(source='updated_by.username', read_only=True)

    class Meta:
        model = PolicyDocument
        fields = ['slug', 'title', 'sections', 'updated_by', 'updated_by_username', 'updated_at']
        read_only_fields = ['slug', 'updated_by', 'updated_by_username', 'updated_at']

    def validate_sections(self, value):
        if not isinstance(value, list):
            raise serializers.ValidationError('Sections must be a list of [heading, content] pairs.')
        cleaned = []
        for item in value:
            if not isinstance(item, (list, tuple)) or len(item) != 2:
                raise serializers.ValidationError('Each section must be a [heading, content] pair.')
            heading = str(item[0]).strip()
            content = str(item[1]).strip()
            if not heading or not content:
                raise serializers.ValidationError('Section heading and content cannot be empty.')
            cleaned.append([heading, content])
        return cleaned


class OrderDetailSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    address = AddressSerializer(read_only=True)
    coupon = CouponSerializer(read_only=True)
    cancellations = OrderCancellationSerializer(many=True, read_only=True)
    refunds = RefundRequestSerializer(many=True, read_only=True)
    store_name = serializers.CharField(source='store.name', read_only=True)
    product_subtotal = serializers.SerializerMethodField()
    allow_cancellation_after_confirmation = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            'id', 'user', 'store', 'store_name', 'address', 'phone', 'payment_method',
            'status', 'total_amount', 'product_subtotal', 'discount_amount', 'coupon',
            'notes', 'items', 'created_at', 'updated_at', 'delivery_charge',
            'delivery_distance_meters', 'free_delivery_discount',
            'delivery_mode_snapshot', 'delivery_settings_snapshot',
            'notification_email', 'cancellations', 'refunds',
            'allow_cancellation_after_confirmation',
        ]

    def get_product_subtotal(self, obj):
        if obj.product_subtotal is not None:
            return str(obj.product_subtotal)
        total = sum((item.unit_price * item.quantity) for item in obj.items.all())
        return str(Decimal(total).quantize(Decimal('0.01')))

    def get_allow_cancellation_after_confirmation(self, obj):
        if not obj.store:
            return False
        settings_obj = getattr(obj.store, 'delivery_settings', None)
        if settings_obj is None:
            settings_obj = StoreDeliverySettings.objects.filter(store=obj.store).first()
        return bool(settings_obj.allow_cancellation_after_confirmation) if settings_obj else False
