def test_import_normalised_and_skipped_bad_row(client):
    r = client.get("/api/devices", params={"page_size": 100})
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 6  # T-7 has an unknown country and is skipped
    by_tag = {d["asset_tag"]: d for d in body["items"]}
    assert by_tag["T-1"]["country"] == "Germany" and by_tag["T-1"]["manufacturer"] == "HP"
    assert by_tag["T-1"]["status"] == "In Use"
    assert by_tag["T-2"]["purchase_date"] == "2023-03-15"  # DD/MM/YYYY parsed


def test_search_filter_sort_paginate(client):
    assert client.get("/api/devices", params={"search": "thinkpad"}).json()["total"] == 1
    assert client.get("/api/devices", params={"country": "Germany"}).json()["total"] == 1
    r = client.get("/api/devices", params={"sort_by": "cost", "sort_dir": "desc", "page_size": 2}).json()
    assert len(r["items"]) == 2 and r["total"] == 6
    assert r["items"][0]["asset_tag"] == "T-1"


def test_invalid_sort_and_page_size_rejected(client):
    assert client.get("/api/devices", params={"sort_by": "password"}).status_code == 422
    assert client.get("/api/devices", params={"page_size": 1000}).status_code == 422


def test_get_missing_device_is_404(client):
    assert client.get("/api/devices/99999").status_code == 404


def test_issues_flagged(client):
    r = client.get("/api/devices", params={"has_issues": True, "page_size": 100}).json()
    issues = {d["asset_tag"]: d["issues"] for d in r["items"]}
    assert "warranty_before_purchase" in issues["T-3"]
    assert "negative_cost" in issues["T-4"] and "missing_serial" in issues["T-4"]
    assert "duplicate_serial" in issues["T-5"] and "duplicate_serial" in issues["T-6"]
    assert "T-1" not in issues


def test_update_validates_input(client):
    dev = client.get("/api/devices", params={"search": "T-2"}).json()["items"][0]
    url = f"/api/devices/{dev['id']}"
    assert client.patch(url, json={"status": "Broken"}).status_code == 422
    assert client.patch(url, json={"cost": -1}).status_code == 422
    assert client.patch(url, json={"nope": 1}).status_code == 422
    assert client.patch(url, json={"model": None}).status_code == 422
    assert client.patch(url, json={"warranty_end": "2000-01-01"}).status_code == 422
    ok = client.patch(url, json={"country": "DE", "assigned_to": "  Zed  "})
    assert ok.status_code == 200
    assert ok.json()["country"] == "Germany" and ok.json()["assigned_to"] == "Zed"


def test_summary_counts(client):
    s = client.get("/api/summary").json()
    assert s["total"] == 6
    assert sum(s["by_status"].values()) == 6
    assert s["with_issues"] >= 4


def test_ai_suggestions_need_approval(client):
    scan = client.post("/api/ai/scan").json()
    assert scan["mode"] == "mock" and scan["created"] > 0
    pending = client.get("/api/suggestions").json()
    neg = next(s for s in pending if s["asset_tag"] == "T-4" and s["field"] == "cost")
    dev = client.get("/api/devices", params={"search": "T-4"}).json()["items"][0]
    assert dev["cost"] == -300  # nothing changed yet

    assert client.post(f"/api/suggestions/{neg['id']}/approve").status_code == 200
    dev = client.get("/api/devices", params={"search": "T-4"}).json()["items"][0]
    assert dev["cost"] == 300
    assert client.post(f"/api/suggestions/{neg['id']}/approve").status_code == 409  # already decided


def test_reject_leaves_record_unchanged(client):
    s = next(x for x in client.get("/api/suggestions").json() if x["asset_tag"] == "T-3")
    assert client.post(f"/api/suggestions/{s['id']}/reject").json()["status"] == "rejected"
    dev = client.get("/api/devices", params={"search": "T-3"}).json()["items"][0]
    assert dev["warranty_end"] == "2020-01-01"


def _make_t6_a_candidate(client):
    """T-6 is In Repair with a user (fine). In Stock + user is a fixable issue, so the AI scan picks it up."""
    dev = client.get("/api/devices", params={"search": "T-6"}).json()["items"][0]
    client.patch(f"/api/devices/{dev['id']}", json={"status": "In Stock"})


def test_ai_output_validation_discards_bad_items(client, monkeypatch):
    from app import ai
    _make_t6_a_candidate(client)
    bad = ai.LLMResponse(suggestions=[
        {"asset_tag": "NOPE", "field": "cost", "suggested_value": "5", "reason": "unknown tag", "confidence": "high"},
        {"asset_tag": "T-6", "field": "status", "suggested_value": "Exploded", "reason": "bad status", "confidence": "high"},
        {"asset_tag": "T-6", "field": "serial_number", "suggested_value": "S", "reason": "field not allowed", "confidence": "low"},
        {"asset_tag": "T-6", "field": "cost", "suggested_value": "-5", "reason": "negative cost", "confidence": "low"},
    ])
    monkeypatch.setattr(ai, "run_model", lambda records, costs: (bad, "mock"))
    scan = client.post("/api/ai/scan").json()
    assert scan["created"] == 0 and scan["discarded"] == 4


def test_ai_failure_returns_502(client, monkeypatch):
    from app import ai

    def boom(records, costs):
        raise ai.AIError("The model timed out.")

    monkeypatch.setattr(ai, "run_model", boom)
    r = client.post("/api/ai/scan")  # T-6 still has no suggestion, so the scan reaches the model
    assert r.status_code == 502
    assert "timed out" in r.json()["detail"]
