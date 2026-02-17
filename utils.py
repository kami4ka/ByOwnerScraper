import re
from typing import Optional


def clean_html(text: Optional[str]) -> str:
    """Strip HTML tags from a string."""
    if not text:
        return ""
    return re.sub(r"<[^>]+>", "", text).strip()


def format_address(item: dict) -> str:
    """Build a full address string from ByOwner property fields."""
    street_parts = [
        item.get("rpm_street_number", ""),
        item.get("rpm_street_direction", ""),
        item.get("rpm_street_name", ""),
        item.get("rpm_street_sufix", ""),
    ]
    street = " ".join(p for p in street_parts if p).strip()

    unit = item.get("rpm_unit_number", "")
    if unit:
        street = f"{street} #{unit}"

    city = item.get("rpm_city", "") or item.get("c_city_name", "") or ""
    state = item.get("r_region_code", "") or item.get("rpm_state", "") or ""
    zip_code = item.get("rpm_zipcode", "")

    city_state_zip = ", ".join(
        p for p in [city, f"{state} {zip_code}".strip()] if p
    )
    if street and city_state_zip:
        return f"{street}, {city_state_zip}"
    return street or city_state_zip


def parse_lot_size(lot_display: Optional[str]) -> str:
    """Extract lot size value from HTML-formatted display string."""
    if not lot_display:
        return ""
    return clean_html(lot_display).replace("\n", " ").strip()


def truncate_description(text: Optional[str], max_length: int = 500) -> str:
    """Truncate description for CSV readability."""
    if not text:
        return ""
    if len(text) <= max_length:
        return text
    return text[:max_length] + "..."


def safe_float(value: Optional[str]) -> Optional[float]:
    """Parse a string to float, returning None on failure."""
    if not value:
        return None
    try:
        return float(value)
    except (ValueError, TypeError):
        return None
