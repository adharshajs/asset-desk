"""Pure-Python normalisation and issue detection (no third-party imports)."""
import re
from datetime import date, datetime

STATUSES = ["In Use", "In Stock", "In Repair", "Retired"]
DEVICE_TYPES = ["laptop", "phone", "monitor", "tablet"]


def _key(value: str) -> str:
    """Lowercase and strip everything but letters: 'U.K.' -> 'uk', 'In-Use' -> 'inuse'."""
    return re.sub(r"[^a-z]", "", value.lower())


COUNTRY_ALIASES = {
    "Germany": ["germany", "de", "deutschland"],
    "United States": ["unitedstates", "us", "usa", "unitedstatesofamerica"],
    "United Kingdom": ["unitedkingdom", "uk", "gb", "greatbritain"],
    "India": ["india", "in"],
    "Singapore": ["singapore", "sg"],
    "France": ["france", "fr"],
    "Spain": ["spain", "es", "espana"],
    "Canada": ["canada", "ca"],
    "Netherlands": ["netherlands", "nl", "holland"],
    "Australia": ["australia", "au"],
}
STATUS_ALIASES = {
    "In Use": ["inuse", "assigned"],
    "In Stock": ["instock", "spare"],
    "In Repair": ["inrepair", "underrepair", "repair"],
    "Retired": ["retired"],
}
MANUFACTURER_ALIASES = {
    "HP": ["hp", "hpinc", "hewlettpackard"],
    "Dell": ["dell", "dellinc"],
    "Lenovo": ["lenovo", "lenovogroup"],
    "Apple": ["apple", "appleinc"],
    "Samsung": ["samsung"],
}


def _invert(aliases: dict[str, list[str]]) -> dict[str, str]:
    return {a: canon for canon, names in aliases.items() for a in names}


_COUNTRY = _invert(COUNTRY_ALIASES)
_STATUS = _invert(STATUS_ALIASES)
_MANUFACTURER = _invert(MANUFACTURER_ALIASES)
COUNTRIES = sorted(COUNTRY_ALIASES)


def normalize_country(value: str | None) -> str | None:
    return _COUNTRY.get(_key(value)) if value else None


def normalize_status(value: str | None) -> str | None:
    return _STATUS.get(_key(value)) if value else None


def normalize_manufacturer(value: str | None) -> str | None:
    return _MANUFACTURER.get(_key(value)) if value else None


def parse_date(value: str | None) -> date | None:
    """Accepts ISO (YYYY-MM-DD) and day-first DD/MM/YYYY. Returns None if unparseable."""
    if not value or not value.strip():
        return None
    value = value.strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    return None


def parse_cost(value: str | None) -> float | None:
    try:
        return float(value) if value is not None and str(value).strip() != "" else None
    except ValueError:
        return None


def blank_to_none(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


# ---- Issue detection -------------------------------------------------------

ISSUE_LABELS = {
    "missing_serial": "Serial number is missing",
    "duplicate_serial": "Serial number is used by another device",
    "warranty_before_purchase": "Warranty ends before the purchase date",
    "missing_cost": "Cost is missing",
    "negative_cost": "Cost is negative",
    "in_use_without_user": "In use but nobody is assigned",
    "user_on_stock_or_retired": "Assigned to a person but in stock or retired",
}
# Serial problems need a physical check, so the AI is never asked to guess them.
AI_FIXABLE = {
    "warranty_before_purchase",
    "missing_cost",
    "negative_cost",
    "in_use_without_user",
    "user_on_stock_or_retired",
}


def detect_issues(d, duplicate_serials: set[str]) -> list[str]:
    """`d` is anything with Device-like attributes (ORM row or simple object)."""
    issues: list[str] = []
    if not d.serial_number:
        issues.append("missing_serial")
    elif d.serial_number in duplicate_serials:
        issues.append("duplicate_serial")
    if d.purchase_date and d.warranty_end and d.warranty_end < d.purchase_date:
        issues.append("warranty_before_purchase")
    if d.cost is None:
        issues.append("missing_cost")
    elif d.cost < 0:
        issues.append("negative_cost")
    if d.status == "In Use" and not d.assigned_to:
        issues.append("in_use_without_user")
    if d.status in ("In Stock", "Retired") and d.assigned_to:
        issues.append("user_on_stock_or_retired")
    return issues
