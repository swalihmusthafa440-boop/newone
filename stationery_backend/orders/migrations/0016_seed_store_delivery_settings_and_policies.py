from django.db import migrations


def seed_defaults(apps, schema_editor):
    Store = apps.get_model('auth_api', 'Store')
    StoreDeliverySettings = apps.get_model('orders', 'StoreDeliverySettings')
    PolicyDocument = apps.get_model('orders', 'PolicyDocument')

    for store in Store.objects.all():
        StoreDeliverySettings.objects.get_or_create(store=store)

    from orders.policy_defaults import DEFAULT_POLICIES
    for slug, payload in DEFAULT_POLICIES.items():
        PolicyDocument.objects.get_or_create(
            slug=slug,
            defaults={
                'title': payload['title'],
                'sections': payload['sections'],
            },
        )


def reverse_noop(apps, schema_editor):
    # Preserve historical settings and policies on reverse
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('orders', '0015_order_delivery_mode_snapshot_and_more'),
    ]

    operations = [
        migrations.RunPython(seed_defaults, reverse_noop),
    ]
