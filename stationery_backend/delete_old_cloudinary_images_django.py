#!/usr/bin/env python3
"""
Delete only the 71 old Cloudinary assets listed in old_cloudinary_assets_review.csv.
Uses the Cloudinary configuration already loaded by this Django project.

Default: dry run.
Actual deletion: py delete_old_cloudinary_images_django.py --delete

Safety:
- Only public IDs beginning with statiomart_migration/ are eligible.
- Any public ID in products_refresh_20261128/ is rejected.
- New URLs must point to products_refresh_20261128/.
- No PostgreSQL product records are changed.
"""
import argparse
import csv
import os
import sys
from pathlib import Path

CSV_FILE = Path("old_cloudinary_assets_review.csv")
OLD_PREFIX = "statiomart_migration/"
NEW_PREFIX = "products_refresh_20261128/"

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--delete", action="store_true",
                        help="Permanently delete the validated old Cloudinary assets")
    args = parser.parse_args()

    if not CSV_FILE.is_file():
        sys.exit(f"Missing {CSV_FILE}. Keep it beside this script.")

    with CSV_FILE.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    required = {"old_cloudinary_public_id", "old_image_url", "new_cloudinary_url"}
    if not rows or not required.issubset(rows[0]):
        sys.exit("CSV is empty or missing required columns. Nothing was changed.")

    public_ids = []
    for row in rows:
        old_id = (row.get("old_cloudinary_public_id") or "").strip()
        old_url = (row.get("old_image_url") or "").strip()
        new_url = (row.get("new_cloudinary_url") or "").strip()

        if not old_id.startswith(OLD_PREFIX) or NEW_PREFIX in old_id:
            sys.exit(f"Safety stop: unexpected old public ID {old_id!r}. Nothing was changed.")
        if not old_url or old_id not in old_url:
            sys.exit(f"Safety stop: old URL/public ID mismatch for {old_id!r}. Nothing was changed.")
        if NEW_PREFIX not in new_url:
            sys.exit(f"Safety stop: new URL does not point to protected new folder for {old_id!r}. Nothing was changed.")
        public_ids.append(old_id)

    if len(public_ids) != len(set(public_ids)):
        sys.exit("Safety stop: duplicate public IDs in CSV. Nothing was changed.")

    print(f"Validated old assets: {len(public_ids)}")
    print(f"Allowed folder: {OLD_PREFIX}")
    print(f"Protected new folder: {NEW_PREFIX}")
    print(f"Mode: {'DELETE' if args.delete else 'DRY RUN'}")

    if not args.delete:
        print("Dry run only. No Cloudinary assets were deleted.")
        print("After reviewing, run: py delete_old_cloudinary_images_django.py --delete")
        return

    # Initialize Django so the project's existing settings configure Cloudinary.
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "stationery_backend.settings")
    try:
        import django
        django.setup()
        import cloudinary
        from cloudinary import uploader
    except Exception as exc:
        sys.exit(f"Could not load Django/Cloudinary configuration: {exc}")

    cfg = cloudinary.config()
    if not cfg.cloud_name or not cfg.api_key or not cfg.api_secret:
        sys.exit("Django loaded, but Cloudinary credentials are not configured. Nothing was deleted.")

    print(f"Using configured Cloudinary cloud: {cfg.cloud_name}")
    deleted = already_missing = failed = 0

    for public_id in public_ids:
        try:
            result = uploader.destroy(public_id, resource_type="image", invalidate=True)
            status = result.get("result")
            if status == "ok":
                print(f"DELETED: {public_id}")
                deleted += 1
            elif status == "not found":
                print(f"ALREADY ABSENT: {public_id}")
                already_missing += 1
            else:
                print(f"FAILED: {public_id} | {result}")
                failed += 1
        except Exception as exc:
            print(f"FAILED: {public_id} | {exc}")
            failed += 1

    print(f"\nFinished. Deleted: {deleted}; already absent: {already_missing}; failed: {failed}")
    print("No database records or products_refresh_20261128 assets were targeted.")

if __name__ == "__main__":
    main()
