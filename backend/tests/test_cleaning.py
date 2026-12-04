from datetime import date
from types import SimpleNamespace

from app import cleaning as c


def test_country_variants():
    for raw in ["DE", "Deutschland", "germany", "GERMANY"]:
        assert c.normalize_country(raw) == "Germany"
    assert c.normalize_country("U.K.") == "United Kingdom"
    assert c.normalize_country("United States of America") == "United States"
    assert c.normalize_country("Atlantis") is None


def test_status_and_manufacturer_variants():
    assert c.normalize_status("IN USE") == "In Use"
    assert c.normalize_status("in-use") == "In Use"
    assert c.normalize_status("instock") == "In Stock"
    assert c.normalize_status("Under repair") == "In Repair"
    assert c.normalize_manufacturer("Hewlett-Packard") == "HP"
    assert c.normalize_manufacturer("SAMSUNG") == "Samsung"


def test_parse_date_iso_and_day_first():
    assert c.parse_date("2024-02-01") == date(2024, 2, 1)
    assert c.parse_date("22/07/2026") == date(2026, 7, 22)
    assert c.parse_date("not a date") is None
    assert c.parse_date("") is None


def _dev(**kw):
    base = dict(serial_number="X", purchase_date=date(2022, 1, 1), warranty_end=date(2025, 1, 1),
                cost=100.0, status="In Use", assigned_to="A")
    base.update(kw)
    return SimpleNamespace(**base)


def test_detect_issues():
    assert c.detect_issues(_dev(), set()) == []
    assert "missing_serial" in c.detect_issues(_dev(serial_number=None), set())
    assert "duplicate_serial" in c.detect_issues(_dev(), {"X"})
    assert "warranty_before_purchase" in c.detect_issues(_dev(warranty_end=date(2021, 1, 1)), set())
    assert "negative_cost" in c.detect_issues(_dev(cost=-5.0), set())
    assert "missing_cost" in c.detect_issues(_dev(cost=None), set())
    assert "in_use_without_user" in c.detect_issues(_dev(assigned_to=None), set())
    assert "user_on_stock_or_retired" in c.detect_issues(_dev(status="Retired"), set())
