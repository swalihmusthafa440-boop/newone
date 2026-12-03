"""Unified Delivery Management & Google Maps Routes API distance service."""

from decimal import Decimal, ROUND_HALF_UP
import logging
import math
import requests
from django.conf import settings

from .models import StoreDeliverySettings

logger = logging.getLogger(__name__)

ROUTES_API_URL = 'https://routes.googleapis.com/directions/v2:computeRoutes'


class DeliveryError(Exception):
    """Raised when delivery cannot be calculated or order is ineligible for delivery."""

    def __init__(self, message, code='delivery_error', distance_meters=None):
        super().__init__(message)
        self.message = message
        self.code = code
        self.distance_meters = distance_meters


def _fmt_rupee(amount: Decimal) -> str:
    q = Decimal(str(amount)).quantize(Decimal('0.01'))
    if q == q.to_integral_value():
        return str(int(q))
    return str(q.normalize())


def validate_coordinates(lat, lng, label='Location'):
    """Validate latitude and longitude and return finite float pair."""
    if lat is None or lng is None:
        raise DeliveryError(f'{label} coordinates are required.', code='missing_coordinates')

    try:
        f_lat = float(lat)
        f_lng = float(lng)
    except (TypeError, ValueError):
        raise DeliveryError(f'{label} coordinates are invalid.', code='invalid_coordinates')

    if not (math.isfinite(f_lat) and math.isfinite(f_lng)):
        raise DeliveryError(f'{label} coordinates are invalid.', code='invalid_coordinates')

    if not (-90.0 <= f_lat <= 90.0) or not (-180.0 <= f_lng <= 180.0):
        raise DeliveryError(f'{label} coordinates are out of range.', code='invalid_coordinates')

    return f_lat, f_lng


def get_road_distance_meters(origin_lat, origin_lng, dest_lat, dest_lng) -> int:
    """
    Calculate actual road distance in meters between shop and customer
    using Google Maps Routes API. Never silently falls back to straight-line distance.
    """
    o_lat, o_lng = validate_coordinates(origin_lat, origin_lng, label='Shop location')
    d_lat, d_lng = validate_coordinates(dest_lat, dest_lng, label='Customer delivery location')

    if round(o_lat, 6) == round(d_lat, 6) and round(o_lng, 6) == round(d_lng, 6):
        return 0

    api_key = getattr(settings, 'GOOGLE_MAPS_API_KEY', '') or ''
    if not api_key:
        logger.error('GOOGLE_MAPS_API_KEY is not configured.')
        raise DeliveryError(
            'Delivery distance service is not configured. Please try again later.',
            code='distance_service_unavailable',
        )

    payload = {
        'origin': {
            'location': {
                'latLng': {'latitude': o_lat, 'longitude': o_lng}
            }
        },
        'destination': {
            'location': {
                'latLng': {'latitude': d_lat, 'longitude': d_lng}
            }
        },
        'travelMode': 'DRIVE',
        'routingPreference': 'TRAFFIC_UNAWARE',
    }
    headers = {
        'Content-Type': 'application/json',
        'X-Goog-Api-Key': api_key,
        'X-Goog-FieldMask': 'routes.distanceMeters',
    }

    try:
        response = requests.post(
            ROUTES_API_URL,
            json=payload,
            headers=headers,
            timeout=8,
        )
    except requests.RequestException as exc:
        logger.exception('Google Maps Routes API request failed: %s', exc)
        raise DeliveryError(
            'Unable to calculate road distance right now. Please try again.',
            code='distance_api_failed',
        )

    if response.status_code != 200:
        logger.error(
            'Google Maps Routes API returned status %s: %s',
            response.status_code,
            response.text[:300],
        )
        raise DeliveryError(
            'Unable to calculate road distance right now. Please try again.',
            code='distance_api_failed',
        )

    try:
        data = response.json()
    except ValueError:
        logger.error('Invalid JSON from Google Maps Routes API.')
        raise DeliveryError(
            'Unable to calculate road distance right now. Please try again.',
            code='distance_api_failed',
        )

    routes = data.get('routes') or []
    if not routes or 'distanceMeters' not in routes[0]:
        raise DeliveryError(
            'No drivable route found between the shop and your delivery location.',
            code='route_unavailable',
        )

    try:
        distance_meters = int(routes[0]['distanceMeters'])
    except (TypeError, ValueError):
        raise DeliveryError(
            'Received invalid road distance from routing service.',
            code='distance_api_failed',
        )

    if distance_meters < 0:
        raise DeliveryError(
            'Received invalid road distance from routing service.',
            code='distance_api_failed',
        )

    return distance_meters


def _calculate_base_charge(delivery_settings: StoreDeliverySettings, distance_meters: int) -> Decimal:
    """Compute base delivery charge before free-delivery rules."""
    if delivery_settings.delivery_mode == 'fixed':
        return Decimal(str(delivery_settings.fixed_delivery_charge)).quantize(
            Decimal('0.01'), rounding=ROUND_HALF_UP
        )

    slabs = sorted(
        delivery_settings.delivery_slabs or [],
        key=lambda s: int(s.get('max_distance_meters', 0)),
    )

    if not slabs:
        return Decimal('0.00')

    matched_charge = None
    highest_slab_distance = 0
    highest_slab_charge = Decimal('0.00')

    for slab in slabs:
        slab_max = int(slab['max_distance_meters'])
        slab_charge = Decimal(str(slab['charge'])).quantize(
            Decimal('0.01'), rounding=ROUND_HALF_UP
        )
        highest_slab_distance = slab_max
        highest_slab_charge = slab_charge
        if distance_meters <= slab_max:
            matched_charge = slab_charge
            break

    if matched_charge is not None:
        return matched_charge

    # Distance exceeded configured slabs (but is still <= max_delivery_distance_meters)
    if (
        delivery_settings.extra_charge_per_km_enabled
        and delivery_settings.extra_charge_per_km > 0
    ):
        extra_meters = max(0, distance_meters - highest_slab_distance)
        extra_km = Decimal(str(math.ceil(extra_meters / 1000.0)))
        extra_fee = (
            extra_km * Decimal(str(delivery_settings.extra_charge_per_km))
        ).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        return (highest_slab_charge + extra_fee).quantize(
            Decimal('0.01'), rounding=ROUND_HALF_UP
        )

    return highest_slab_charge


def calculate_delivery_quote(
    store,
    product_subtotal,
    customer_lat,
    customer_lng,
    distance_meters=None,
):
    """
    Validate delivery eligibility and calculate delivery charge for a store.
    All thresholds are evaluated against product_subtotal and store-specific settings.
    """
    if store is None:
        raise DeliveryError('Store is required.', code='missing_store')

    if store.latitude is None or store.longitude is None:
        raise DeliveryError('Shop location is not configured.', code='missing_shop_location')

    delivery_settings = StoreDeliverySettings.get_or_create_for_store(store)

    if not delivery_settings.delivery_enabled:
        raise DeliveryError(
            'Delivery is currently disabled for this store.',
            code='delivery_disabled',
        )

    subtotal = Decimal(str(product_subtotal)).quantize(
        Decimal('0.01'), rounding=ROUND_HALF_UP
    )

    if distance_meters is None:
        distance_meters = get_road_distance_meters(
            store.latitude,
            store.longitude,
            customer_lat,
            customer_lng,
        )

    # Rule 6: Maximum Delivery Distance
    if distance_meters > delivery_settings.max_delivery_distance_meters:
        raise DeliveryError(
            'Delivery is not available at your location.',
            code='max_distance_exceeded',
            distance_meters=distance_meters,
        )

    # Rule 1: Minimum Order Amount
    if subtotal < delivery_settings.minimum_order_amount:
        raise DeliveryError(
            f'Minimum order amount is ₹{_fmt_rupee(delivery_settings.minimum_order_amount)}.',
            code='minimum_order_not_met',
            distance_meters=distance_meters,
        )

    # Rule 5: Distance-Based Minimum Order Amount
    if (
        distance_meters > delivery_settings.distance_min_order_threshold_meters
        and subtotal < delivery_settings.distance_based_min_order_amount
    ):
        raise DeliveryError(
            f'Minimum order amount for your delivery location is ₹{_fmt_rupee(delivery_settings.distance_based_min_order_amount)}.',
            code='distance_minimum_order_not_met',
            distance_meters=distance_meters,
        )

    base_charge = _calculate_base_charge(delivery_settings, distance_meters)
    delivery_charge = base_charge
    free_delivery_discount = Decimal('0.00')
    free_delivery_reason = None

    if delivery_settings.free_delivery_enabled:
        # Rule 2: Free Delivery Distance
        if distance_meters <= delivery_settings.free_delivery_distance_meters:
            delivery_charge = Decimal('0.00')
            free_delivery_discount = base_charge
            free_delivery_reason = 'distance'
        # Rule 4: Free Delivery Based on Order Amount
        elif (
            delivery_settings.free_delivery_min_order_amount > 0
            and subtotal >= delivery_settings.free_delivery_min_order_amount
        ):
            delivery_charge = Decimal('0.00')
            free_delivery_discount = base_charge
            free_delivery_reason = 'order_amount'

    return {
        'eligible': True,
        'distance_meters': distance_meters,
        'distance_km': round(distance_meters / 1000.0, 2),
        'delivery_charge': delivery_charge,
        'base_delivery_charge': base_charge,
        'free_delivery_discount': free_delivery_discount,
        'free_delivery_reason': free_delivery_reason,
        'delivery_mode': delivery_settings.delivery_mode,
        'settings_snapshot': delivery_settings.to_snapshot(),
    }
