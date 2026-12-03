from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient

from auth_api.models import Store, UserRole
from orders.delivery_service import DeliveryError, calculate_delivery_quote
from orders.models import (
    Address,
    Order,
    OrderCancellation,
    OrderItem,
    PolicyDocument,
    RefundRequest,
    StoreDeliverySettings,
)
from products.models import Category, Product


class DeliverySystemComprehensiveTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.superuser = User.objects.create_superuser(
            username='platform_admin',
            email='admin@zyrumart.test',
            password='AdminPass123!',
        )
        self.owner_a = User.objects.create_user(
            username='owner_a',
            password='OwnerPass123!',
            is_staff=True,
        )
        UserRole.objects.create(user=self.owner_a, role='shop_owner')
        self.store_a = Store.objects.create(
            name='Shop A',
            owner=self.owner_a,
            admin_whatsapp_number='919999999901',
            latitude=Decimal('10.786700'),
            longitude=Decimal('76.654800'),
        )

        self.owner_b = User.objects.create_user(
            username='owner_b',
            password='OwnerPass123!',
            is_staff=True,
        )
        UserRole.objects.create(user=self.owner_b, role='shop_owner')
        self.store_b = Store.objects.create(
            name='Shop B',
            owner=self.owner_b,
            admin_whatsapp_number='919999999902',
            latitude=Decimal('10.790000'),
            longitude=Decimal('76.660000'),
        )

        self.customer = User.objects.create_user(
            username='cust_1',
            password='CustPass123!',
        )
        UserRole.objects.create(user=self.customer, role='customer')

        self.category = Category.objects.create(name='Stationery', slug='stationery')
        self.product_a_40 = Product.objects.create(
            name='Pen Pack',
            category=self.category,
            store=self.store_a,
            price=Decimal('40.00'),
            stock=50,
            is_active=True,
        )
        self.product_a_60 = Product.objects.create(
            name='Notebook',
            category=self.category,
            store=self.store_a,
            price=Decimal('60.00'),
            stock=50,
            is_active=True,
        )
        self.product_a_100 = Product.objects.create(
            name='Art Kit',
            category=self.category,
            store=self.store_a,
            price=Decimal('100.00'),
            stock=50,
            is_active=True,
        )
        self.product_b_100 = Product.objects.create(
            name='Shop B Folder',
            category=self.category,
            store=self.store_b,
            price=Decimal('100.00'),
            stock=50,
            is_active=True,
        )

    # ---- Delivery Rules Tests (1-15) ----

    def test_1_order_below_50_blocked(self):
        with self.assertRaises(DeliveryError) as ctx:
            calculate_delivery_quote(
                self.store_a, Decimal('40.00'), 10.7870, 76.6550, distance_meters=200
            )
        self.assertEqual(ctx.exception.message, 'Minimum order amount is ₹50.')

    def test_2_delivery_within_100_meters_is_free(self):
        quote = calculate_delivery_quote(
            self.store_a, Decimal('60.00'), 10.7870, 76.6550, distance_meters=100
        )
        self.assertEqual(quote['delivery_charge'], Decimal('0.00'))
        self.assertEqual(quote['free_delivery_discount'], Decimal('10.00'))

    def test_3_delivery_at_350_meters_is_free(self):
        quote = calculate_delivery_quote(
            self.store_a, Decimal('60.00'), 10.7870, 76.6550, distance_meters=350
        )
        self.assertEqual(quote['delivery_charge'], Decimal('0.00'))

    def test_4_delivery_at_500_meters_is_10(self):
        quote = calculate_delivery_quote(
            self.store_a, Decimal('60.00'), 10.7870, 76.6550, distance_meters=500
        )
        self.assertEqual(quote['delivery_charge'], Decimal('10.00'))

    def test_5_delivery_at_1km_is_10_with_min_50(self):
        quote = calculate_delivery_quote(
            self.store_a, Decimal('50.00'), 10.7870, 76.6550, distance_meters=1000
        )
        self.assertEqual(quote['delivery_charge'], Decimal('10.00'))

    def test_6_delivery_at_1_5km_is_15(self):
        quote = calculate_delivery_quote(
            self.store_a, Decimal('100.00'), 10.7870, 76.6550, distance_meters=1500
        )
        self.assertEqual(quote['delivery_charge'], Decimal('15.00'))

    def test_7_delivery_at_2km_is_15(self):
        quote = calculate_delivery_quote(
            self.store_a, Decimal('120.00'), 10.7870, 76.6550, distance_meters=2000
        )
        self.assertEqual(quote['delivery_charge'], Decimal('15.00'))

    def test_8_delivery_at_2_5km_is_15(self):
        quote = calculate_delivery_quote(
            self.store_a, Decimal('100.00'), 10.7870, 76.6550, distance_meters=2500
        )
        self.assertEqual(quote['delivery_charge'], Decimal('15.00'))

    def test_9_delivery_beyond_2_5km_unavailable(self):
        with self.assertRaises(DeliveryError) as ctx:
            calculate_delivery_quote(
                self.store_a, Decimal('500.00'), 10.7870, 76.6550, distance_meters=2501
            )
        self.assertEqual(ctx.exception.message, 'Delivery is not available at your location.')

    def test_10_order_300_or_more_is_free_within_max_distance(self):
        quote = calculate_delivery_quote(
            self.store_a, Decimal('300.00'), 10.7870, 76.6550, distance_meters=2000
        )
        self.assertEqual(quote['delivery_charge'], Decimal('0.00'))
        self.assertEqual(quote['free_delivery_discount'], Decimal('15.00'))

    def test_11_distance_above_1km_below_100_blocked(self):
        with self.assertRaises(DeliveryError) as ctx:
            calculate_delivery_quote(
                self.store_a, Decimal('80.00'), 10.7870, 76.6550, distance_meters=1500
            )
        self.assertEqual(
            ctx.exception.message,
            'Minimum order amount for your delivery location is ₹100.',
        )

    def test_12_distance_above_1km_order_100_allowed(self):
        quote = calculate_delivery_quote(
            self.store_a, Decimal('100.00'), 10.7870, 76.6550, distance_meters=1500
        )
        self.assertEqual(quote['delivery_charge'], Decimal('15.00'))

    def test_13_fixed_delivery_mode(self):
        settings_a = StoreDeliverySettings.get_or_create_for_store(self.store_a)
        settings_a.delivery_mode = 'fixed'
        settings_a.fixed_delivery_charge = Decimal('25.00')
        settings_a.save()

        quote = calculate_delivery_quote(
            self.store_a, Decimal('100.00'), 10.7870, 76.6550, distance_meters=800
        )
        self.assertEqual(quote['delivery_charge'], Decimal('25.00'))
        self.assertEqual(quote['delivery_mode'], 'fixed')

    def test_14_distance_based_delivery_mode_custom_slabs(self):
        settings_a = StoreDeliverySettings.get_or_create_for_store(self.store_a)
        settings_a.delivery_mode = 'distance_based'
        settings_a.delivery_slabs = [
            {'max_distance_meters': 1000, 'charge': '12.00'},
            {'max_distance_meters': 2500, 'charge': '22.00'},
        ]
        settings_a.save()

        q1 = calculate_delivery_quote(
            self.store_a, Decimal('100.00'), 10.7870, 76.6550, distance_meters=600
        )
        q2 = calculate_delivery_quote(
            self.store_a, Decimal('100.00'), 10.7870, 76.6550, distance_meters=1800
        )
        self.assertEqual(q1['delivery_charge'], Decimal('12.00'))
        self.assertEqual(q2['delivery_charge'], Decimal('22.00'))

    def test_15_free_delivery_enabled_and_disabled(self):
        settings_a = StoreDeliverySettings.get_or_create_for_store(self.store_a)
        settings_a.free_delivery_enabled = False
        settings_a.save()

        q_near = calculate_delivery_quote(
            self.store_a, Decimal('350.00'), 10.7870, 76.6550, distance_meters=100
        )
        self.assertEqual(q_near['delivery_charge'], Decimal('10.00'))
        self.assertEqual(q_near['free_delivery_discount'], Decimal('0.00'))

        settings_a.free_delivery_enabled = True
        settings_a.save()
        q_near_free = calculate_delivery_quote(
            self.store_a, Decimal('350.00'), 10.7870, 76.6550, distance_meters=100
        )
        self.assertEqual(q_near_free['delivery_charge'], Decimal('0.00'))

    def test_routes_api_failure_never_silently_charges(self):
        with patch('orders.delivery_service.get_road_distance_meters') as mock_dist:
            mock_dist.side_effect = DeliveryError(
                'Unable to calculate road distance right now. Please try again.',
                code='distance_api_failed',
            )
            res = self.client.post(
                '/api/delivery-charge/preview/',
                {
                    'latitude': 10.79,
                    'longitude': 76.66,
                    'items': [{'product_id': self.product_a_100.id, 'quantity': 1}],
                },
                format='json',
            )
            self.assertEqual(res.status_code, 400)
            self.assertEqual(res.data['code'], 'distance_api_failed')

    # ---- Multi-Store Tests ----

    def test_new_shop_receives_default_settings_and_isolation(self):
        settings_a = self.store_a.delivery_settings
        settings_b = self.store_b.delivery_settings
        self.assertEqual(settings_a.minimum_order_amount, Decimal('50.00'))
        self.assertEqual(settings_b.free_delivery_distance_meters, 350)

        # Shop A changes its settings; Shop B must remain untouched
        self.client.force_authenticate(user=self.owner_a)
        res = self.client.patch(
            '/api/delivery-settings/',
            {'minimum_order_amount': '75.00', 'fixed_delivery_charge': '30.00'},
            format='json',
        )
        self.assertEqual(res.status_code, 200)
        settings_b.refresh_from_db()
        self.assertEqual(settings_b.minimum_order_amount, Decimal('50.00'))

        # Customer cannot modify delivery settings
        self.client.force_authenticate(user=self.customer)
        res_cust = self.client.patch(
            '/api/delivery-settings/',
            {'minimum_order_amount': '1.00'},
            format='json',
        )
        self.assertEqual(res_cust.status_code, 403)

    # ---- Policy Tests ----

    def test_policies_load_and_admin_only_update(self):
        # Public load
        res = self.client.get('/api/policies/privacy-policy/')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['title'], 'Privacy Policy')

        # Customer cannot update
        self.client.force_authenticate(user=self.customer)
        res_c = self.client.patch(
            '/api/policies/privacy-policy/',
            {'title': 'Hacked'},
            format='json',
        )
        self.assertEqual(res_c.status_code, 403)

        # Shop Owner cannot update
        self.client.force_authenticate(user=self.owner_a)
        res_s = self.client.patch(
            '/api/policies/privacy-policy/',
            {'title': 'Shop Hacked'},
            format='json',
        )
        self.assertEqual(res_s.status_code, 403)

        # Platform Admin can update
        self.client.force_authenticate(user=self.superuser)
        res_a = self.client.patch(
            '/api/policies/privacy-policy/',
            {
                'title': 'Privacy Policy Updated',
                'sections': [['1. Intro', 'Updated privacy details.']],
            },
            format='json',
        )
        self.assertEqual(res_a.status_code, 200)

        res_public = self.client.get('/api/policies/privacy-policy/')
        self.assertEqual(res_public.data['title'], 'Privacy Policy Updated')

    # ---- Order, Historical Protection, Cancellation & Refund Tests ----

    def test_historical_order_preserved_and_new_order_uses_new_system(self):
        addr = Address.objects.create(
            user=self.customer,
            name='Test User',
            phone='9876543210',
            address_line1='Main Road',
            state='Kerala',
            latitude=Decimal('10.788000'),
            longitude=Decimal('76.656000'),
        )
        old_order = Order.objects.create(
            user=self.customer,
            address=addr,
            store=self.store_a,
            total_amount=Decimal('104.00'),
            delivery_charge=Decimal('4.00'),
            delivery_distance_meters=1600,
        )
        OrderItem.objects.create(
            order=old_order,
            product=self.product_a_100,
            product_name='Art Kit',
            quantity=1,
            unit_price=Decimal('100.00'),
        )

        # Place new order with mocked road distance = 1500m (charge ₹15)
        self.client.force_authenticate(user=self.customer)
        with patch('orders.delivery_service.get_road_distance_meters', return_value=1500):
            res = self.client.post(
                '/api/orders/',
                {
                    'address_id': addr.id,
                    'payment_method': 'cod',
                    'items': [{'product_id': self.product_a_100.id, 'quantity': 1}],
                },
                format='json',
            )
        self.assertEqual(res.status_code, 201)
        self.assertEqual(Decimal(res.data['delivery_charge']), Decimal('15.00'))
        self.assertEqual(Decimal(res.data['total_amount']), Decimal('115.00'))
        self.assertEqual(res.data['delivery_distance_meters'], 1500)

        # Verify historical order is completely unchanged
        old_order.refresh_from_db()
        self.assertEqual(old_order.delivery_charge, Decimal('4.00'))
        self.assertEqual(old_order.total_amount, Decimal('104.00'))

        # Cancellation history & refund record
        new_order_id = res.data['id']
        cancel_res = self.client.post(
            f'/api/orders/{new_order_id}/cancel/',
            {'reason': 'Ordered by mistake'},
            format='json',
        )
        self.assertEqual(cancel_res.status_code, 200)
        self.assertEqual(OrderCancellation.objects.filter(order_id=new_order_id).count(), 1)

        refund_res = self.client.post(
            '/api/refunds/',
            {
                'order': new_order_id,
                'reason_category': 'cancelled_prepaid',
                'description': 'Requesting refund for cancelled order',
                'amount': '115.00',
            },
            format='json',
        )
        self.assertEqual(refund_res.status_code, 201)
        self.assertEqual(RefundRequest.objects.filter(order_id=new_order_id).count(), 1)
