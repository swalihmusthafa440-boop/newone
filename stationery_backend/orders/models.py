from django.db import models
from django.contrib.auth.models import User
from products.models import Product
from django.conf import settings


from decimal import Decimal
from django.core.exceptions import ValidationError

class Coupon(models.Model):
    DISCOUNT_TYPES = [
        ('percent', 'Percentage'),
        ('fixed', 'Fixed Amount'),
    ]
    code = models.CharField(max_length=50, unique=True)
    description = models.CharField(max_length=200, blank=True)
    discount_type = models.CharField(max_length=10, choices=DISCOUNT_TYPES, default='percent')
    discount_value = models.DecimalField(max_digits=10, decimal_places=2)
    min_order_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    max_uses = models.PositiveIntegerField(default=0, help_text='0 = unlimited')
    uses = models.PositiveIntegerField(default=0)
    valid_from = models.DateTimeField(auto_now_add=True)
    valid_until = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.code} ({self.discount_value}{'%' if self.discount_type == 'percent' else '₹ off'})"

    def is_valid_for_amount(self, order_amount=0):
        from django.utils import timezone
        now = timezone.now()
        if not self.is_active:
            return False, 'Coupon is inactive'
        if self.valid_until and now > self.valid_until:
            return False, 'Coupon has expired'
        if self.max_uses > 0 and self.uses >= self.max_uses:
            return False, 'Coupon usage limit reached'
        if float(order_amount) < float(self.min_order_amount):
            return False, f'Minimum order amount is ₹{self.min_order_amount}'
        return True, 'Valid'


class Address(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True, related_name='addresses')
    name = models.CharField(max_length=200)
    phone = models.CharField(max_length=20)
    address_line1 = models.CharField(max_length=300)

    state = models.CharField(max_length=100)

    is_saved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True
    )
    
    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True
    )

    class Meta:
        verbose_name_plural = 'addresses'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.name} `"


class Order(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('confirmed', 'Confirmed'),
        ('shipped', 'Shipped'),
        ('delivered', 'Delivered'),
        ('cancelled', 'Cancelled'),
    ]
    PAYMENT_CHOICES = [
        ('cod', 'Cash on Delivery'),
    ]

    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='orders')
    address = models.ForeignKey(Address, on_delete=models.PROTECT,null=True,blank=True)
    phone = models.CharField(max_length=15, blank=True)
    payment_method = models.CharField(max_length=20, choices=PAYMENT_CHOICES, default='cod')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    coupon = models.ForeignKey(Coupon, on_delete=models.SET_NULL, null=True, blank=True)
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    delivery_charge = models.DecimalField(max_digits=10,decimal_places=2,default=0)
    delivery_distance_meters = models.PositiveIntegerField(default=0)
    product_subtotal = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    free_delivery_discount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    delivery_mode_snapshot = models.CharField(max_length=20, blank=True, default='')
    delivery_settings_snapshot = models.JSONField(default=dict, blank=True)
    notification_email = models.EmailField(blank=True,null=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    store = models.ForeignKey(
        "auth_api.Store",
        on_delete=models.PROTECT,
        related_name="orders",
        null=True,
        blank=True,
    )


    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        name = self.address.name if self.address else 'Guest'
        return f"Order #{self.id} - {name}"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    product_name = models.CharField(max_length=200, blank=True)
    quantity = models.PositiveIntegerField()
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)

    @property
    def subtotal(self):
        return self.quantity * self.unit_price

    def __str__(self):
        return f"{self.product.name} x {self.quantity}"






class DeliveryCashHandover(models.Model):
    order = models.OneToOneField(
        'Order',
        on_delete=models.CASCADE,
        related_name='delivery_handover'
    )
    delivery_boy_name = models.CharField(max_length=150)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    amount_handed_over = models.DecimalField(
        max_digits=12, decimal_places=2, default=0
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='delivery_handovers'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def remaining_amount(self):
        return self.total_amount - self.amount_handed_over

    def clean(self):
        if self.total_amount < 0 or self.amount_handed_over < 0:
            raise ValidationError("Amounts cannot be negative.")
        if self.amount_handed_over > self.total_amount:
            raise ValidationError(
                "Amount handed over cannot exceed the total amount."
            )

    def __str__(self):
        return f"Cash handover for Order #{self.order_id}"


class CustomerCredit(models.Model):
    order = models.OneToOneField(
        'Order',
        on_delete=models.CASCADE,
        related_name='customer_credit'
    )
    order_amount = models.DecimalField(max_digits=12, decimal_places=2)
    amount_paid = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    credit_amount = models.DecimalField(max_digits=12, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def total_payments(self):
        return self.payments.aggregate(
            total=models.Sum('amount')
        )['total'] or Decimal('0.00')

    @property
    def remaining_credit(self):
        return max(
            Decimal('0.00'),
            self.credit_amount - self.total_payments
        )

    def clean(self):
        if min(self.order_amount, self.amount_paid, self.credit_amount) < 0:
            raise ValidationError("Amounts cannot be negative.")
        if self.amount_paid + self.credit_amount != self.order_amount:
            raise ValidationError(
                "Amount paid plus credit must equal order amount."
            )

    def __str__(self):
        return f"Credit for Order #{self.order_id}"


class CustomerCreditPayment(models.Model):
    PAYMENT_METHODS = [
        ('cash', 'Cash'),
        ('upi', 'UPI'),
    ]

    credit = models.ForeignKey(
        CustomerCredit,
        on_delete=models.CASCADE,
        related_name='payments'
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    method = models.CharField(
        max_length=10,
        choices=PAYMENT_METHODS,
        default='cash'
    )
    notes = models.CharField(max_length=250, blank=True)
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def clean(self):
        if self.amount <= 0:
            raise ValidationError("Payment must be greater than zero.")

    def __str__(self):
        return f"Payment ₹{self.amount} for credit #{self.credit_id}"

class CustomerCreditPermission(models.Model):
    store = models.ForeignKey(
        'auth_api.Store',
        on_delete=models.CASCADE,
        related_name='customer_credit_permissions'
    )
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='store_credit_permissions'
    )
    is_allowed = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['store', 'customer'],
                name='unique_store_customer_credit_permission'
            )
        ]

    def __str__(self):
        status = 'Allowed' if self.is_allowed else 'Not Allowed'
        return f'{self.store.name} - {self.customer.username} - {status}'


class Notification(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='notifications'
    )
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name='notifications'
    )
    title = models.CharField(max_length=150)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.title} - {self.user}'

class PushSubscription(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='push_subscriptions'
    )
    endpoint = models.URLField(max_length=1000, unique=True)
    p256dh = models.CharField(max_length=255)
    auth = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Push subscription - {self.user}"


def default_delivery_slabs():
    """Return default distance-based delivery slabs for Zyru Mart shops."""
    return [
        {'max_distance_meters': 1000, 'charge': '10.00'},
        {'max_distance_meters': 2500, 'charge': '15.00'},
    ]


class StoreDeliverySettings(models.Model):
    """Per-store delivery configuration and cancellation rules."""

    DELIVERY_MODE_CHOICES = [
        ('distance_based', 'Distance-Based Delivery Charge'),
        ('fixed', 'Fixed Delivery Charge'),
    ]

    store = models.OneToOneField(
        'auth_api.Store',
        on_delete=models.CASCADE,
        related_name='delivery_settings',
    )
    delivery_enabled = models.BooleanField(default=True)
    delivery_mode = models.CharField(
        max_length=20,
        choices=DELIVERY_MODE_CHOICES,
        default='distance_based',
    )
    fixed_delivery_charge = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('10.00'),
    )
    delivery_slabs = models.JSONField(default=default_delivery_slabs)
    free_delivery_enabled = models.BooleanField(default=True)
    free_delivery_distance_meters = models.PositiveIntegerField(default=350)
    free_delivery_min_order_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('300.00'),
    )
    minimum_order_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('100.00'),
    )
    distance_min_order_threshold_meters = models.PositiveIntegerField(default=1000)
    distance_based_min_order_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('100.00'),
    )
    max_delivery_distance_meters = models.PositiveIntegerField(default=2500)
    extra_charge_per_km_enabled = models.BooleanField(default=False)
    extra_charge_per_km = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
    )
    allow_cancellation_after_confirmation = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @classmethod
    def get_or_create_for_store(cls, store):
        obj, _ = cls.objects.get_or_create(store=store)
        return obj

    def to_snapshot(self):
        return {
            'delivery_enabled': self.delivery_enabled,
            'delivery_mode': self.delivery_mode,
            'fixed_delivery_charge': str(self.fixed_delivery_charge),
            'delivery_slabs': self.delivery_slabs,
            'free_delivery_enabled': self.free_delivery_enabled,
            'free_delivery_distance_meters': self.free_delivery_distance_meters,
            'free_delivery_min_order_amount': str(self.free_delivery_min_order_amount),
            'minimum_order_amount': str(self.minimum_order_amount),
            'distance_min_order_threshold_meters': self.distance_min_order_threshold_meters,
            'distance_based_min_order_amount': str(self.distance_based_min_order_amount),
            'max_delivery_distance_meters': self.max_delivery_distance_meters,
            'extra_charge_per_km_enabled': self.extra_charge_per_km_enabled,
            'extra_charge_per_km': str(self.extra_charge_per_km),
        }

    def __str__(self):
        return f"DeliverySettings({self.store.name})"


class OrderCancellation(models.Model):
    """Tracks order cancellation requests, approvals, and full history."""

    STATUS_CHOICES = [
        ('requested', 'Requested'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('completed', 'Completed'),
    ]
    INITIATOR_ROLES = [
        ('customer', 'Customer'),
        ('shop_owner', 'Shop Owner'),
        ('admin', 'Admin'),
    ]

    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name='cancellations',
    )
    initiated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='initiated_cancellations',
    )
    initiator_role = models.CharField(
        max_length=20,
        choices=INITIATOR_ROLES,
        default='customer',
    )
    reason = models.TextField()
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='completed',
    )
    review_note = models.TextField(blank=True, default='')
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_cancellations',
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Cancellation #{self.id} for Order #{self.order_id} ({self.status})"


class RefundRequest(models.Model):
    """Tracks customer refund requests and admin/shop owner processing."""

    REASON_CHOICES = [
        ('damaged', 'Damaged Product'),
        ('incorrect', 'Incorrect Product'),
        ('missing', 'Missing Product'),
        ('cancelled_prepaid', 'Cancelled Prepaid Order'),
        ('other', 'Other'),
    ]
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('rejected', 'Rejected'),
    ]

    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name='refunds',
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='refund_requests',
    )
    reason_category = models.CharField(max_length=30, choices=REASON_CHOICES)
    description = models.TextField()
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    payment_method = models.CharField(max_length=20, default='cod')
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending',
    )
    admin_note = models.TextField(blank=True, default='')
    processed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='processed_refunds',
    )
    processed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Refund #{self.id} for Order #{self.order_id} ({self.status})"


class PolicyDocument(models.Model):
    """Editable platform policy pages managed by Admin."""

    slug = models.SlugField(max_length=80, unique=True)
    title = models.CharField(max_length=200)
    sections = models.JSONField(default=list)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='updated_policies',
    )
    updated_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['slug']

    def __str__(self):
        return f"{self.title} ({self.slug})"


