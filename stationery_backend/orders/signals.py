from django.db.models.signals import post_save
from django.dispatch import receiver

from auth_api.models import Store
from .models import StoreDeliverySettings


@receiver(post_save, sender=Store)
def create_default_store_delivery_settings(sender, instance, created, **kwargs):
    """Automatically provision default delivery settings when a new shop is registered."""
    if created:
        StoreDeliverySettings.objects.get_or_create(store=instance)
