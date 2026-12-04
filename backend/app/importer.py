import csv
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import cleaning as c
from .models import Device


def import_csv(db: Session, path: str) -> dict:
    """Load the CSV once. Safe, unambiguous variants are normalised on the way in;
    real data problems (duplicate serials, bad costs...) are kept and flagged later."""
    if db.scalar(select(func.count()).select_from(Device)):
        return {"skipped": True, "reason": "database already has devices"}

    stats = {"imported": 0, "skipped_rows": 0, "normalised": 0, "unrecognised": 0}
    seen_tags: set[str] = set()
    with Path(path).open(newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            tag = c.blank_to_none(row.get("asset_tag"))
            if not tag or tag in seen_tags:
                stats["skipped_rows"] += 1
                continue
            seen_tags.add(tag)

            country = c.normalize_country(row.get("country"))
            status = c.normalize_status(row.get("status"))
            manufacturer = c.normalize_manufacturer(row.get("manufacturer"))
            device_type = (c.blank_to_none(row.get("device_type")) or "").lower()
            for raw, clean in (
                (row.get("country"), country),
                (row.get("status"), status),
                (row.get("manufacturer"), manufacturer),
            ):
                if clean is None:
                    stats["unrecognised"] += 1
                elif clean != (raw or "").strip():
                    stats["normalised"] += 1
            if not (country and status and manufacturer and device_type in c.DEVICE_TYPES):
                stats["skipped_rows"] += 1
                continue

            db.add(
                Device(
                    asset_tag=tag,
                    serial_number=c.blank_to_none(row.get("serial_number")),
                    device_type=device_type,
                    manufacturer=manufacturer,
                    model=c.blank_to_none(row.get("model")) or "Unknown",
                    status=status,
                    assigned_to=c.blank_to_none(row.get("assigned_to")),
                    country=country,
                    purchase_date=c.parse_date(row.get("purchase_date")),
                    warranty_end=c.parse_date(row.get("warranty_end")),
                    cost=c.parse_cost(row.get("cost")),
                )
            )
            stats["imported"] += 1
    db.commit()
    return stats
