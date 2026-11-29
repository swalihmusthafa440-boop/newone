#!/usr/bin/env python3
"""
Safely update ONLY image_url for matched live products.
Default mode is DRY RUN. Use --apply to perform PATCH requests.
Never deletes Cloudinary assets.
"""
import argparse
import csv
import os
import sys
import time
import requests

API_BASE = "https://statiomart-api.onrender.com/api/products/"
CSV_FILE = "product_image_mapping_review.csv"

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="Actually PATCH image_url values")
    parser.add_argument("--include-demo2-banner", action="store_true",
                        help="Include local product 75 Demo 2 (its image appears to be a banner)")
    args = parser.parse_args()

    token = os.environ.get("STATIOMART_ADMIN_TOKEN", "").strip()
    if args.apply and not token:
        sys.exit("Missing STATIOMART_ADMIN_TOKEN. Set it in PowerShell; do not paste it into this script.")

    if not os.path.exists(CSV_FILE):
        sys.exit(f"Cannot find {CSV_FILE}. Keep this script and the CSV in the same folder.")

    with open(CSV_FILE, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    ready = []
    for row in rows:
        if row.get("status") != "READY FOR REVIEW":
            continue
        if not row.get("live_product_id") or not row.get("new_cloudinary_url"):
            continue
        # Local product 75 / Live product 77 has a banner image, not a normal product photo.
        if row.get("local_product_id") == "75" and not args.include_demo2_banner:
            print("SKIP banner-like image:", row["local_product_name"], "-> Live ID", row["live_product_id"])
            continue
        ready.append(row)

    print(f"\nMode: {'APPLY' if args.apply else 'DRY RUN'}")
    print(f"Rows selected: {len(ready)}")
    print("Only image_url will be changed. No products or Cloudinary files will be deleted.\n")

    headers = {"Accept": "application/json"}
    if args.apply:
        headers["Authorization"] = f"Bearer {token}"

    session = requests.Session()
    session.headers.update(headers)
    ok = failed = 0

    for row in ready:
        pid = row["live_product_id"]
        expected_name = row["live_product_name"]
        url = row["new_cloudinary_url"]

        try:
            current = session.get(f"{API_BASE}{pid}/", timeout=30)
            if current.status_code != 200:
                print(f"FAIL GET ID {pid}: {current.url} | HTTP {current.status_code} | {current.text[:400]}")
                failed += 1
                continue
            data = current.json()
            if data.get("name") != expected_name:
                print(f"STOP ID {pid}: name mismatch. Expected {expected_name!r}, got {data.get('name')!r}")
                failed += 1
                continue

            if not args.apply:
                print(f"CHECK OK: ID {pid} | {expected_name} | URL ready")
                ok += 1
                continue

            response = session.patch(
                f"{API_BASE}{pid}/",
                data={"image_url": url},
                timeout=30,
            )
            if response.status_code not in (200, 202):
                print(f"FAIL PATCH ID {pid}: HTTP {response.status_code} {response.text[:300]}")
                failed += 1
                continue

            updated = response.json()
            returned_url = updated.get("display_image") or updated.get("image_url")
            if returned_url == url or updated.get("image_url") == url:
                print(f"UPDATED: ID {pid} | {expected_name}")
                ok += 1
            else:
                print(f"VERIFY MANUALLY ID {pid}: PATCH returned HTTP {response.status_code}; response image URL differs")
                failed += 1
            time.sleep(0.15)

        except requests.RequestException as exc:
            print(f"NETWORK ERROR ID {pid}: {exc}")
            failed += 1

    print(f"\nFinished. Successful checks/updates: {ok}; failures: {failed}")
    if not args.apply:
        print("This was a dry run. Review the list, then run with --apply to update.")
    else:
        print("Do not delete old Cloudinary assets yet. First verify the live website and API images.")

if __name__ == "__main__":
    main()
