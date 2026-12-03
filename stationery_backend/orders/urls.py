from django.urls import path
from . import views
from . import credit_views
from . import management_views

urlpatterns = [
    # Existing routes
    path('addresses/', views.AddressListCreateView.as_view(), name='address-list'),
    path('addresses/<int:pk>/', views.AddressDetailView.as_view(), name='address-detail'),
    path('orders/', views.OrderListCreateView.as_view(), name='order-list'),
    path('orders/<int:pk>/', views.OrderDetailView.as_view(), name='order-detail'),
    path('orders/<int:order_id>/cancel/', management_views.OrderCancelView.as_view(), name='order-cancel'),
    path('coupons/validate/', views.validate_coupon, name='coupon-validate'),

    # Delivery cash handover
    path(
        'orders/<int:order_id>/delivery-handover/',
        credit_views.DeliveryCashHandoverView.as_view(),
        name='delivery-handover',
    ),

    # Admin credit management
    path('credits/', credit_views.AdminCreditsView.as_view(), name='admin-credits'),
    path('credits/<int:credit_id>/', credit_views.AdminCreditDetailView.as_view(), name='admin-credit-detail'),
    path('credits/<int:credit_id>/payments/', credit_views.RecordCreditPaymentView.as_view(), name='record-credit-payment'),

    # Customer credit page
    path('my-credits/', credit_views.MyCreditsView.as_view(), name='my-credits'),
    path('notifications/', views.NotificationListView.as_view(), name='notifications'),
    path('notifications/<int:pk>/read/', views.NotificationReadView.as_view(), name='notification-read'),
    path('push/subscribe/', views.PushSubscriptionView.as_view(), name='push-subscribe'),
    path('delivery-charge/preview/', views.delivery_charge_preview, name='delivery-charge-preview'),

    # Shop Owner Delivery Settings & Admin Inspection
    path('delivery-settings/', management_views.ShopDeliverySettingsView.as_view(), name='shop-delivery-settings'),
    path('admin/delivery-settings/', management_views.AdminAllStoresDeliverySettingsView.as_view(), name='admin-delivery-settings'),

    # Cancellations & Refunds
    path('cancellations/', management_views.OrderCancellationListView.as_view(), name='cancellation-list'),
    path('cancellations/<int:pk>/review/', management_views.OrderCancellationReviewView.as_view(), name='cancellation-review'),
    path('refunds/', management_views.RefundRequestListCreateView.as_view(), name='refund-list-create'),
    path('refunds/<int:pk>/', management_views.RefundRequestManageView.as_view(), name='refund-manage'),

    # Policy Management
    path('policies/', management_views.PolicyListView.as_view(), name='policy-list'),
    path('policies/<slug:slug>/', management_views.PolicyDetailView.as_view(), name='policy-detail'),
]