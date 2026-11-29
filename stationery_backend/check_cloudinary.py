from products.models import Product
from cloudinary.api import resource

for p in Product.objects.exclude(image=""):
    public_id = p.image.name.rsplit(".", 1)[0]
    try:
        resource(public_id)
        print("OK:", p.id, p.name, public_id)
    except Exception as e:
        print("MISSING:", p.id, p.name, public_id, str(e))
