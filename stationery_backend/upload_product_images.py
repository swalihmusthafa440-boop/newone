import csv
from pathlib import Path
from datetime import datetime

import cloudinary.uploader
from django.conf import settings
from products.models import Product

media_root = Path(settings.MEDIA_ROOT)
batch = "products_refresh_20261128"
report_path = Path("cloudinary_upload_report.csv")

rows = []
success = 0
failed = 0

products = Product.objects.exclude(image="").order_by("id")

print("Starting Cloudinary upload...")
print("Products to process:", products.count())

for p in products:
    relative_path = Path(p.image.name)
    local_path = media_root / relative_path

    if not local_path.is_file():
        failed += 1
        rows.append({
            "local_product_id": p.id,
            "product_name": p.name,
            "local_file": str(relative_path),
            "public_id": "",
            "secure_url": "",
            "status": "LOCAL FILE MISSING",
        })
        continue

    public_id = f"{batch}/local_{p.id}_{local_path.stem}"

    try:
        result = cloudinary.uploader.upload(
            str(local_path),
            public_id=public_id,
            resource_type="image",
            overwrite=False,
            unique_filename=False,
        )

        success += 1
        print("UPLOADED:", p.name, "->", result["public_id"])

        rows.append({
            "local_product_id": p.id,
            "product_name": p.name,
            "local_file": str(relative_path),
            "public_id": result["public_id"],
            "secure_url": result["secure_url"],
            "status": "UPLOADED",
        })

    except Exception as exc:
        failed += 1
        print("FAILED:", p.name, str(exc))

        rows.append({
            "local_product_id": p.id,
            "product_name": p.name,
            "local_file": str(relative_path),
            "public_id": public_id,
            "secure_url": "",
            "status": "FAILED: " + str(exc),
        })

with report_path.open("w", newline="", encoding="utf-8-sig") as file:
    writer = csv.DictWriter(
        file,
        fieldnames=[
            "local_product_id",
            "product_name",
            "local_file",
            "public_id",
            "secure_url",
            "status",
        ],
    )
    writer.writeheader()
    writer.writerows(rows)

print("\n=== UPLOAD SUMMARY ===")
print("Successful:", success)
print("Failed:", failed)
print("Report:", report_path.resolve())
print("Database changes: NONE")
