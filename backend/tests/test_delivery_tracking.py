"""Delivery-note (Lieferschein/İrsaliye) tracking: stable line_id, delivered_line_ids, delivery_log."""
import os
import uuid
from datetime import datetime, timezone

import pytest
import requests
from pymongo import MongoClient

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
ADMIN_EMAIL = "admin@arigastro.com"
ADMIN_PASSWORD = "admin123"


@pytest.fixture(scope="module")
def s():
    sess = requests.Session()
    r = sess.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}, timeout=30)
    if r.status_code != 200:
        pytest.skip("login failed")
    return sess


@pytest.fixture(scope="module")
def customer_id(s):
    r = s.get(f"{API}/customers", params={"page_size": 1}, timeout=30)
    assert r.status_code == 200
    d = r.json()
    items = d.get("items", d) if isinstance(d, dict) else d
    assert items, "no customers"
    return items[0]["id"]


@pytest.fixture(scope="module")
def created(s):
    ids = []
    yield ids
    for qid in ids:
        s.delete(f"{API}/quotes/{qid}", timeout=30)


def _item(title, price=10):
    return {"title": title, "code": title, "quantity": 1, "unit_price": price, "features": []}


def _create(s, customer_id, created, titles):
    r = s.post(f"{API}/quotes", json={
        "customer_id": customer_id, "valid_until": "2026-12-31", "currency": "EUR",
        "notes": "TEST_delivery", "items": [_item(t) for t in titles],
    }, timeout=30)
    assert r.status_code == 200, r.text
    q = r.json()
    created.append(q["id"])
    return q


def _get(s, qid):
    r = s.get(f"{API}/quotes/{qid}", timeout=30)
    assert r.status_code == 200
    return r.json()


def _delivered_titles(q):
    ids = set(q.get("delivered_line_ids", []))
    return [it["title"] for it in q["items"] if it["line_id"] in ids]


def _log_titles(q):
    m = {it["line_id"]: it["title"] for it in q["items"]}
    return [m.get(e["line_id"]) for e in q.get("delivery_log", [])]


# --- create assigns line ids
def test_create_assigns_line_ids(s, customer_id, created):
    q = _create(s, customer_id, created, ["TEST_A", "TEST_B", "TEST_C"])
    lids = [it["line_id"] for it in q["items"]]
    assert all(isinstance(x, str) and x for x in lids)
    assert len(set(lids)) == 3
    assert q["delivered_line_ids"] == []
    g = _get(s, q["id"])
    assert [it["line_id"] for it in g["items"]] == lids
    assert "delivered_items" not in g


# --- delivery note marks delivered + log
def test_delivery_note_marks_and_logs(s, customer_id, created):
    q = _create(s, customer_id, created, ["TEST_A", "TEST_B", "TEST_C"])
    r = s.post(f"{API}/quotes/{q['id']}/delivery-note", json={"indexes": [1]}, timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["delivery_no"].endswith("-L1") and d["seq"] == 1 and d["indexes"] == [1]
    g = _get(s, q["id"])
    assert _delivered_titles(g) == ["TEST_B"]
    assert len(g["delivery_log"]) == 1
    e = g["delivery_log"][0]
    assert e["line_id"] == g["items"][1]["line_id"] and e["delivery_no"] == d["delivery_no"]
    datetime.fromisoformat(e["at"])
    assert "delivered_items" not in g
    # second delivery of same item -> second log entry, seq 2
    r2 = s.post(f"{API}/quotes/{q['id']}/delivery-note", json={"indexes": [1, 2, 99]}, timeout=30)
    assert r2.status_code == 200 and r2.json()["indexes"] == [1, 2] and r2.json()["delivery_no"].endswith("-L2")
    g = _get(s, q["id"])
    assert sorted(_delivered_titles(g)) == ["TEST_B", "TEST_C"]
    assert _log_titles(g) == ["TEST_B", "TEST_B", "TEST_C"]


def test_delivery_note_invalid(s, customer_id, created):
    q = _create(s, customer_id, created, ["TEST_A"])
    r = s.post(f"{API}/quotes/{q['id']}/delivery-note", json={"indexes": [5, -1]}, timeout=30)
    assert r.status_code == 400
    r = s.post(f"{API}/quotes/{q['id']}/delivery-note", json={"indexes": []}, timeout=30)
    assert r.status_code == 400
    r = s.post(f"{API}/quotes/nonexistent-xyz/delivery-note", json={"indexes": [0]}, timeout=30)
    assert r.status_code == 404


# --- edits: insert at start/middle keeps delivered on right item
def test_edit_insert_keeps_status(s, customer_id, created):
    q = _create(s, customer_id, created, ["TEST_A", "TEST_B", "TEST_C"])
    s.post(f"{API}/quotes/{q['id']}/delivery-note", json={"indexes": [1]}, timeout=30)
    g = _get(s, q["id"])
    items = g["items"]
    new_items = [_item("TEST_NEW0")] + items[:2] + [_item("TEST_MID")] + items[2:]
    r = s.put(f"{API}/quotes/{q['id']}", json={"items": new_items}, timeout=30)
    assert r.status_code == 200, r.text
    g2 = _get(s, q["id"])
    assert [it["title"] for it in g2["items"]] == ["TEST_NEW0", "TEST_A", "TEST_B", "TEST_MID", "TEST_C"]
    assert _delivered_titles(g2) == ["TEST_B"]
    assert _log_titles(g2) == ["TEST_B"]
    assert g2["delivery_log"][0]["at"] == g["delivery_log"][0]["at"]
    assert all(it.get("line_id") for it in g2["items"])


# --- edits: delete delivered item removes flag & log; delete non-delivered keeps others
def test_edit_delete(s, customer_id, created):
    q = _create(s, customer_id, created, ["TEST_A", "TEST_B", "TEST_C", "TEST_D"])
    s.post(f"{API}/quotes/{q['id']}/delivery-note", json={"indexes": [1, 3]}, timeout=30)
    g = _get(s, q["id"])
    items = g["items"]
    # delete non-delivered A (index 0)
    r = s.put(f"{API}/quotes/{q['id']}", json={"items": items[1:]}, timeout=30)
    assert r.status_code == 200
    g2 = _get(s, q["id"])
    assert _delivered_titles(g2) == ["TEST_B", "TEST_D"]
    # delete delivered B
    items2 = [it for it in g2["items"] if it["title"] != "TEST_B"]
    r = s.put(f"{API}/quotes/{q['id']}", json={"items": items2}, timeout=30)
    assert r.status_code == 200
    g3 = _get(s, q["id"])
    assert [it["title"] for it in g3["items"]] == ["TEST_C", "TEST_D"]
    assert _delivered_titles(g3) == ["TEST_D"]
    assert _log_titles(g3) == ["TEST_D"]
    assert len(g3["delivered_line_ids"]) == 1


# --- status-only PUT doesn't wipe delivery state
def test_status_only_put_keeps_delivery(s, customer_id, created):
    q = _create(s, customer_id, created, ["TEST_A", "TEST_B"])
    s.post(f"{API}/quotes/{q['id']}/delivery-note", json={"indexes": [0]}, timeout=30)
    r = s.put(f"{API}/quotes/{q['id']}", json={"status": "kabul"}, timeout=30)
    assert r.status_code == 200
    g = _get(s, q["id"])
    assert g["status"] == "kabul"
    assert _delivered_titles(g) == ["TEST_A"] and len(g["delivery_log"]) == 1


# --- legacy migration
def test_legacy_migration(s, customer_id):
    mc = MongoClient(os.environ.get("MONGO_URL", "mongodb://localhost:27017"))
    db = mc[os.environ.get("DB_NAME", "aricrm_db")]
    qid = f"TEST_legacy_{uuid.uuid4().hex[:8]}"
    now = datetime.now(timezone.utc).isoformat()
    db.quotes.insert_one({
        "id": qid, "quote_no": f"TEST-LEG-{qid[-4:]}", "customer_id": customer_id, "currency": "EUR",
        "vat_rate": 0, "discount_rate": 0, "valid_until": "2026-12-31", "notes": "", "status": "taslak",
        "items": [_item("TEST_L0"), _item("TEST_L1"), _item("TEST_L2")],
        "delivered_items": [1], "issue_date": now, "created_at": now, "updated_at": now,
        "revision_of": None, "revision_number": 0,
    })
    try:
        g = _get(s, qid)
        assert "delivered_items" not in g
        assert all(it.get("line_id") for it in g["items"])
        assert _delivered_titles(g) == ["TEST_L1"]
        raw = db.quotes.find_one({"id": qid})
        assert "delivered_items" not in raw
        assert raw["delivered_line_ids"] == [raw["items"][1]["line_id"]]
        # second GET stable
        g2 = _get(s, qid)
        assert [it["line_id"] for it in g2["items"]] == [it["line_id"] for it in g["items"]]
    finally:
        db.quotes.delete_one({"id": qid})
        mc.close()


# --- delivery date (iteration 26): explicit date, default now, invalid date
def test_delivery_note_with_date(s, customer_id, created):
    q = _create(s, customer_id, created, ["TEST_A", "TEST_B"])
    r = s.post(f"{API}/quotes/{q['id']}/delivery-note", json={"indexes": [0], "date": "2026-11-20"}, timeout=30)
    assert r.status_code == 200, r.text
    assert r.json()["at"] == "2026-11-20T12:00:00+00:00"
    g = _get(s, q["id"])
    assert g["delivery_log"][0]["at"] == "2026-11-20T12:00:00+00:00"
    assert _delivered_titles(g) == ["TEST_A"]


def test_delivery_note_without_date_uses_now(s, customer_id, created):
    q = _create(s, customer_id, created, ["TEST_A"])
    before = datetime.now(timezone.utc)
    r = s.post(f"{API}/quotes/{q['id']}/delivery-note", json={"indexes": [0]}, timeout=30)
    assert r.status_code == 200
    at = datetime.fromisoformat(r.json()["at"])
    assert abs((at - before).total_seconds()) < 120
    r = s.post(f"{API}/quotes/{q['id']}/delivery-note", json={"indexes": [0], "date": None}, timeout=30)
    assert r.status_code == 200
    assert abs((datetime.fromisoformat(r.json()["at"]) - before).total_seconds()) < 120


def test_delivery_note_invalid_date(s, customer_id, created):
    q = _create(s, customer_id, created, ["TEST_A"])
    for bad in ["abc", "2026-13-01", "20.11.2026"]:
        r = s.post(f"{API}/quotes/{q['id']}/delivery-note", json={"indexes": [0], "date": bad}, timeout=30)
        assert r.status_code == 400, (bad, r.text)
    g = _get(s, q["id"])
    assert g.get("delivery_log", []) == [] and g["delivered_line_ids"] == []
    assert int(g.get("delivery_note_seq", 0)) == 0


def test_legacy_then_new_dated_delivery(s, customer_id):
    mc = MongoClient(os.environ.get("MONGO_URL"))
    db = mc[os.environ.get("DB_NAME")]
    qid = f"TEST_legacy_{uuid.uuid4().hex[:8]}"
    now = datetime.now(timezone.utc).isoformat()
    db.quotes.insert_one({
        "id": qid, "quote_no": f"TEST-LEG-{qid[-4:]}", "customer_id": customer_id, "currency": "EUR",
        "vat_rate": 19, "discount_rate": 0, "valid_until": "2026-12-31", "notes": "", "status": "kabul",
        "items": [_item("TEST_L0"), _item("TEST_L1"), _item("TEST_L2")],
        "delivered_items": [1], "issue_date": now, "created_at": now, "updated_at": now,
        "revision_of": None, "revision_number": 0,
    })
    try:
        # PUT before any GET (legacy) adding an item
        g = _get(s, qid)
        r = s.put(f"{API}/quotes/{qid}", json={"items": g["items"] + [_item("TEST_L3")]}, timeout=30)
        assert r.status_code == 200
        g2 = _get(s, qid)
        assert _delivered_titles(g2) == ["TEST_L1"]
        assert g2.get("delivery_log", []) == []
        r = s.post(f"{API}/quotes/{qid}/delivery-note", json={"indexes": [3], "date": "2026-11-20"}, timeout=30)
        assert r.status_code == 200 and r.json()["delivery_no"].endswith("-L1")
        g3 = _get(s, qid)
        assert sorted(_delivered_titles(g3)) == ["TEST_L1", "TEST_L3"]
        assert _log_titles(g3) == ["TEST_L3"]
    finally:
        db.quotes.delete_one({"id": qid})
        mc.close()


def test_legacy_put_without_prior_get(s, customer_id):
    mc = MongoClient(os.environ.get("MONGO_URL"))
    db = mc[os.environ.get("DB_NAME")]
    qid = f"TEST_legacy_{uuid.uuid4().hex[:8]}"
    now = datetime.now(timezone.utc).isoformat()
    items = [_item("TEST_L0"), _item("TEST_L1")]
    db.quotes.insert_one({
        "id": qid, "quote_no": f"TEST-LEG-{qid[-4:]}", "customer_id": customer_id, "currency": "EUR",
        "vat_rate": 0, "discount_rate": 0, "valid_until": "2026-12-31", "notes": "", "status": "taslak",
        "items": items, "delivered_items": [1], "issue_date": now, "created_at": now, "updated_at": now,
        "revision_of": None, "revision_number": 0,
    })
    try:
        r = s.put(f"{API}/quotes/{qid}", json={"status": "kabul"}, timeout=30)
        assert r.status_code == 200
        g = _get(s, qid)
        assert _delivered_titles(g) == ["TEST_L1"]
    finally:
        db.quotes.delete_one({"id": qid})
        mc.close()


# --- iteration 27: edit delivery date / delete delivery
def _two_deliveries(s, customer_id, created):
    q = _create(s, customer_id, created, ["TEST_A", "TEST_B", "TEST_C"])
    r1 = s.post(f"{API}/quotes/{q['id']}/delivery-note", json={"indexes": [0, 1], "date": "2026-11-01"}, timeout=30)
    r2 = s.post(f"{API}/quotes/{q['id']}/delivery-note", json={"indexes": [1, 2], "date": "2026-11-05"}, timeout=30)
    assert r1.status_code == 200 and r2.status_code == 200
    return q, r1.json()["delivery_no"], r2.json()["delivery_no"]


def test_update_delivery_date(s, customer_id, created):
    q, l1, l2 = _two_deliveries(s, customer_id, created)
    r = s.put(f"{API}/quotes/{q['id']}/deliveries/{l1}", json={"date": "2026-11-15"}, timeout=30)
    assert r.status_code == 200, r.text
    g = _get(s, q["id"])
    for e in g["delivery_log"]:
        exp = "2026-11-15T12:00:00+00:00" if e["delivery_no"] == l1 else "2026-11-05T12:00:00+00:00"
        assert e["at"] == exp, e
    assert len(g["delivery_log"]) == 4


def test_update_delivery_date_errors(s, customer_id, created):
    q, l1, l2 = _two_deliveries(s, customer_id, created)
    for bad in ["abc", "2026-02-30", "15.11.2026", ""]:
        r = s.put(f"{API}/quotes/{q['id']}/deliveries/{l1}", json={"date": bad}, timeout=30)
        assert r.status_code == 400, (bad, r.status_code, r.text)
    r = s.put(f"{API}/quotes/{q['id']}/deliveries/XX-L9", json={"date": "2026-11-15"}, timeout=30)
    assert r.status_code == 404
    r = s.put(f"{API}/quotes/nonexistent-xyz/deliveries/{l1}", json={"date": "2026-11-15"}, timeout=30)
    assert r.status_code == 404
    r = s.delete(f"{API}/quotes/{q['id']}/deliveries/XX-L9", timeout=30)
    assert r.status_code == 404
    g = _get(s, q["id"])
    assert sorted(e["at"][:10] for e in g["delivery_log"]) == ["2026-11-01", "2026-11-01", "2026-11-05", "2026-11-05"]


def test_delete_delivery(s, customer_id, created):
    q, l1, l2 = _two_deliveries(s, customer_id, created)
    r = s.delete(f"{API}/quotes/{q['id']}/deliveries/{l1}", timeout=30)
    assert r.status_code == 200, r.text
    g = _get(s, q["id"])
    assert sorted(_delivered_titles(g)) == ["TEST_B", "TEST_C"]  # A only in L1 -> open
    assert all(e["delivery_no"] == l2 for e in g["delivery_log"])
    assert sorted(_log_titles(g)) == ["TEST_B", "TEST_C"]
    assert int(g["delivery_note_seq"]) == 2
    r = s.post(f"{API}/quotes/{q['id']}/delivery-note", json={"indexes": [0]}, timeout=30)
    assert r.status_code == 200 and r.json()["delivery_no"].endswith("-L3")
    # delete again -> 404
    assert s.delete(f"{API}/quotes/{q['id']}/deliveries/{l1}", timeout=30).status_code == 404


def test_delete_delivery_keeps_legacy(s, customer_id):
    mc = MongoClient(os.environ.get("MONGO_URL"))
    db = mc[os.environ.get("DB_NAME")]
    qid = f"TEST_legacy_{uuid.uuid4().hex[:8]}"
    now = datetime.now(timezone.utc).isoformat()
    db.quotes.insert_one({
        "id": qid, "quote_no": f"TEST-LEG-{qid[-4:]}", "customer_id": customer_id, "currency": "EUR",
        "vat_rate": 0, "discount_rate": 0, "valid_until": "2026-12-31", "notes": "", "status": "kabul",
        "items": [_item("TEST_L0"), _item("TEST_L1"), _item("TEST_L2")],
        "delivered_items": [1], "issue_date": now, "created_at": now, "updated_at": now,
        "revision_of": None, "revision_number": 0,
    })
    try:
        r = s.post(f"{API}/quotes/{qid}/delivery-note", json={"indexes": [2]}, timeout=30)
        no = r.json()["delivery_no"]
        r = s.delete(f"{API}/quotes/{qid}/deliveries/{no}", timeout=30)
        assert r.status_code == 200
        g = _get(s, qid)
        assert _delivered_titles(g) == ["TEST_L1"]
        assert g["delivery_log"] == []
    finally:
        db.quotes.delete_one({"id": qid})
        mc.close()


def test_delete_delivery_legacy_redelivered(s, customer_id):
    """Edge: legacy-delivered item that is also in a new delivery; deleting the new one."""
    mc = MongoClient(os.environ.get("MONGO_URL"))
    db = mc[os.environ.get("DB_NAME")]
    qid = f"TEST_legacy_{uuid.uuid4().hex[:8]}"
    now = datetime.now(timezone.utc).isoformat()
    db.quotes.insert_one({
        "id": qid, "quote_no": f"TEST-LEG-{qid[-4:]}", "customer_id": customer_id, "currency": "EUR",
        "vat_rate": 0, "discount_rate": 0, "valid_until": "2026-12-31", "notes": "", "status": "kabul",
        "items": [_item("TEST_L0"), _item("TEST_L1")],
        "delivered_items": [1], "issue_date": now, "created_at": now, "updated_at": now,
        "revision_of": None, "revision_number": 0,
    })
    try:
        r = s.post(f"{API}/quotes/{qid}/delivery-note", json={"indexes": [1]}, timeout=30)
        no = r.json()["delivery_no"]
        s.delete(f"{API}/quotes/{qid}/deliveries/{no}", timeout=30)
        g = _get(s, qid)
        print("legacy+redelivered after delete:", _delivered_titles(g))
        assert _delivered_titles(g) == ["TEST_L1"], "legacy delivered status lost"
    finally:
        db.quotes.delete_one({"id": qid})
        mc.close()


def test_delivery_endpoints_require_auth():
    r = requests.put(f"{API}/quotes/x/deliveries/y", json={"date": "2026-11-15"}, timeout=30)
    assert r.status_code in (401, 403)
    r = requests.delete(f"{API}/quotes/x/deliveries/y", timeout=30)
    assert r.status_code in (401, 403)
