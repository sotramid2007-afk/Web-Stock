import io
import os
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

_tmp_db = Path(__file__).resolve().parent.parent / "test_voltstock.db"
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_tmp_db.as_posix()}")

from app.main import app  # noqa: E402
from app.rate_limit import auth_rate_limiter  # noqa: E402
from seed import seed_database  # noqa: E402


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    auth_rate_limiter.reset()
    yield
    auth_rate_limiter.reset()


@pytest.fixture(scope="module")
def sales_client():
    seed_database(reset=True)
    with TestClient(app) as c:
        yield c


def _auth_header(client: TestClient, identifier: str, password: str) -> dict:
    resp = client.post(
        "/api/auth/login",
        json={"identifier": identifier, "password": password},
    )
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_customers_crud_and_search(sales_client: TestClient):
    seed_database(reset=True)
    admin_hdr = _auth_header(sales_client, "admin@voltstock.io", "Admin123!")
    staff_hdr = _auth_header(sales_client, "staff@voltstock.io", "Staff123!")

    # Staff can create customers (needed for quick-add during sale)
    c1 = sales_client.post(
        "/api/customers",
        headers=staff_hdr,
        json={
            "name": "Sokha Dara",
            "phone": "012-345-678",
            "address": "Phnom Penh",
            "note": "Prefers ABA transfer",
        },
    )
    assert c1.status_code == 201, c1.text
    c1_data = c1.json()
    assert c1_data["name"] == "Sokha Dara"
    assert c1_data["phone"] == "012-345-678"
    assert c1_data["sales_count"] == 0

    c2 = sales_client.post(
        "/api/customers",
        headers=admin_hdr,
        json={"name": "Channary Virak", "phone": "098-765-432"},
    )
    assert c2.status_code == 201

    # Search by name
    by_name = sales_client.get("/api/customers", params={"search": "Sokha"}, headers=staff_hdr)
    assert by_name.status_code == 200
    assert len(by_name.json()) == 1
    assert by_name.json()[0]["name"] == "Sokha Dara"

    # Search by phone
    by_phone = sales_client.get("/api/customers", params={"search": "098-765"}, headers=staff_hdr)
    assert by_phone.status_code == 200
    assert len(by_phone.json()) == 1
    assert by_phone.json()[0]["name"] == "Channary Virak"

    # Update customer
    upd = sales_client.put(
        f"/api/customers/{c1_data['id']}",
        headers=staff_hdr,
        json={"phone": "012-999-888", "note": "VIP buyer"},
    )
    assert upd.status_code == 200
    assert upd.json()["phone"] == "012-999-888"
    assert upd.json()["note"] == "VIP buyer"

    # Staff cannot delete customers (Admin only)
    assert (
        sales_client.delete(f"/api/customers/{c2.json()['id']}", headers=staff_hdr).status_code
        == 403
    )

    # Admin can delete unused customer
    assert (
        sales_client.delete(f"/api/customers/{c2.json()['id']}", headers=admin_hdr).status_code
        == 204
    )
    assert (
        sales_client.get(f"/api/customers/{c2.json()['id']}", headers=admin_hdr).status_code
        == 404
    )


def test_atomic_stock_deduction_and_block_oversell(sales_client: TestClient):
    seed_database(reset=True)
    admin_hdr = _auth_header(sales_client, "admin@voltstock.io", "Admin123!")

    items = sales_client.get("/api/items", headers=admin_hdr).json()["items"]
    lap = next(i for i in items if i["sku"] == "VS-LAP-001")  # qty 24, price 1399.00
    low = next(i for i in items if i["sku"] == "VS-AUD-010")  # qty 5, price 269.00
    oos = next(i for i in items if i["sku"] == "VS-PWR-014")  # qty 0

    start_lap_qty = lap["quantity"]
    start_low_qty = low["quantity"]

    # 1. Sale where 2nd item exceeds available stock MUST fail & rollback 1st item atomically
    oversell = sales_client.post(
        "/api/sales",
        headers=admin_hdr,
        json={
            "items": [
                {"item_id": lap["id"], "quantity": 2},
                {"item_id": low["id"], "quantity": start_low_qty + 1},
            ],
            "payment_method": "ABA",
            "payment_status": "paid",
        },
    )
    assert oversell.status_code == 400
    assert "Insufficient stock" in oversell.json()["detail"]

    # Verify item #1 was NOT partially deducted
    assert sales_client.get(f"/api/items/{lap['id']}", headers=admin_hdr).json()["quantity"] == start_lap_qty
    assert sales_client.get(f"/api/items/{low['id']}", headers=admin_hdr).json()["quantity"] == start_low_qty

    # 2. Out-of-stock item blocked
    oos_resp = sales_client.post(
        "/api/sales",
        headers=admin_hdr,
        json={
            "items": [{"item_id": oos["id"], "quantity": 1}],
            "payment_method": "Cash",
            "payment_status": "paid",
        },
    )
    assert oos_resp.status_code == 400

    # 3. Duplicate lines for the same item whose combined qty exceeds stock are blocked
    dup_over = sales_client.post(
        "/api/sales",
        headers=admin_hdr,
        json={
            "items": [
                {"item_id": low["id"], "quantity": 3},
                {"item_id": low["id"], "quantity": 3},
            ],
            "payment_method": "Wing",
            "payment_status": "paid",
        },
    )
    assert dup_over.status_code == 400
    assert sales_client.get(f"/api/items/{low['id']}", headers=admin_hdr).json()["quantity"] == start_low_qty

    # 4. Valid multi-item Walk-in sale atomically deducts stock & logs linked Stock-Out movements
    ok_sale = sales_client.post(
        "/api/sales",
        headers=admin_hdr,
        json={
            "customer_id": None,
            "items": [
                {"item_id": lap["id"], "quantity": 2},
                {"item_id": low["id"], "quantity": 3},
            ],
            "payment_method": "KHQR",
            "payment_status": "paid",
            "payment_reference": "KHQR-55201",
        },
    )
    assert ok_sale.status_code == 201, ok_sale.text
    sale_data = ok_sale.json()
    assert sale_data["customer_name"] == "Walk-in Customer"
    assert sale_data["invoice_no"].startswith("INV-")
    assert sale_data["paid_at"] is not None
    expected_subtotal = round(2 * 1399.00 + 3 * 269.00, 2)
    assert sale_data["subtotal"] == expected_subtotal
    assert sale_data["total_amount"] == expected_subtotal

    # Verify exact stock deduction
    assert sales_client.get(f"/api/items/{lap['id']}", headers=admin_hdr).json()["quantity"] == start_lap_qty - 2
    assert sales_client.get(f"/api/items/{low['id']}", headers=admin_hdr).json()["quantity"] == start_low_qty - 3

    # Verify linked stock_out movements were created with sale_id and sale_invoice_no
    movs = sales_client.get(
        f"/api/movements?item_id={lap['id']}&movement_type=stock_out",
        headers=admin_hdr,
    ).json()["movements"]
    linked = [m for m in movs if m["sale_id"] == sale_data["id"]]
    assert len(linked) == 1
    assert linked[0]["quantity_change"] == -2
    assert linked[0]["sale_invoice_no"] == sale_data["invoice_no"]


def test_discount_math_percentage_fixed_and_clamping_never_below_zero(sales_client: TestClient):
    seed_database(reset=True)
    admin_hdr = _auth_header(sales_client, "admin@voltstock.io", "Admin123!")

    items = sales_client.get("/api/items", headers=admin_hdr).json()["items"]
    mouse = next(i for i in items if i["sku"] == "VS-AUD-005")  # qty 64, price 79.00

    # 1. Percentage discount: 10% off 2 x $100.00 = $200.00 -> -$20.00 -> $180.00
    pct_sale = sales_client.post(
        "/api/sales",
        headers=admin_hdr,
        json={
            "items": [{"item_id": mouse["id"], "quantity": 2, "unit_price": "100.00"}],
            "has_discount": True,
            "discount_type": "percent",
            "discount_value": "10",
            "payment_method": "ABA",
            "payment_status": "paid",
        },
    )
    assert pct_sale.status_code == 201, pct_sale.text
    d1 = pct_sale.json()
    assert d1["has_discount"] is True
    assert d1["discount_type"] == "percent"
    assert d1["subtotal"] == 200.00
    assert d1["discount_amount"] == 20.00
    assert d1["total_amount"] == 180.00

    # 2. Fixed discount: $25.50 off $100.00 -> $74.50
    fixed_sale = sales_client.post(
        "/api/sales",
        headers=admin_hdr,
        json={
            "items": [{"item_id": mouse["id"], "quantity": 1, "unit_price": "100.00"}],
            "has_discount": True,
            "discount_type": "fixed",
            "discount_value": "25.50",
            "payment_method": "Wing",
            "payment_status": "paid",
        },
    )
    assert fixed_sale.status_code == 201, fixed_sale.text
    d2 = fixed_sale.json()
    assert d2["has_discount"] is True
    assert d2["discount_type"] == "fixed"
    assert d2["discount_amount"] == 25.50
    assert d2["total_amount"] == 74.50

    # 3. Fixed discount exceeding subtotal ($500 off $100) -> clamped to $100, total NEVER below 0
    over_fixed = sales_client.post(
        "/api/sales",
        headers=admin_hdr,
        json={
            "items": [{"item_id": mouse["id"], "quantity": 1, "unit_price": "100.00"}],
            "has_discount": True,
            "discount_type": "fixed",
            "discount_value": "500.00",
            "payment_method": "Cash",
            "payment_status": "paid",
        },
    )
    assert over_fixed.status_code == 201, over_fixed.text
    d3 = over_fixed.json()
    assert d3["discount_amount"] == 100.00
    assert d3["total_amount"] == 0.00

    # 4. Percentage > 100% (150% off $80) -> clamped to 100%, total NEVER below 0
    over_pct = sales_client.post(
        "/api/sales",
        headers=admin_hdr,
        json={
            "items": [{"item_id": mouse["id"], "quantity": 1, "unit_price": "80.00"}],
            "has_discount": True,
            "discount_type": "percent",
            "discount_value": "150",
            "payment_method": "ACLEDA",
            "payment_status": "paid",
        },
    )
    assert over_pct.status_code == 201, over_pct.text
    d4 = over_pct.json()
    assert d4["discount_value"] == 100.00
    assert d4["discount_amount"] == 80.00
    assert d4["total_amount"] == 0.00

    # 5. has_discount=False ignores discount fields
    no_disc = sales_client.post(
        "/api/sales",
        headers=admin_hdr,
        json={
            "items": [{"item_id": mouse["id"], "quantity": 1, "unit_price": "50.00"}],
            "has_discount": False,
            "discount_type": "fixed",
            "discount_value": "20.00",
            "payment_method": "Cash",
            "payment_status": "paid",
        },
    )
    assert no_disc.status_code == 201
    d5 = no_disc.json()
    assert d5["has_discount"] is False
    assert d5["discount_type"] == "none"
    assert d5["discount_amount"] == 0.00
    assert d5["total_amount"] == 50.00


def test_paid_at_timestamps_mark_paid_filtering_buyer_lookup_dashboard_and_backup(
    sales_client: TestClient,
):
    seed_database(reset=True)
    admin_hdr = _auth_header(sales_client, "admin@voltstock.io", "Admin123!")

    # Create two customers
    cust_a = sales_client.post(
        "/api/customers",
        headers=admin_hdr,
        json={"name": "Dara Pich", "phone": "012-111-222"},
    ).json()
    cust_b = sales_client.post(
        "/api/customers",
        headers=admin_hdr,
        json={"name": "Bopha Kim", "phone": "016-333-444"},
    ).json()

    items = sales_client.get("/api/items", headers=admin_hdr).json()["items"]
    kb = next(i for i in items if i["sku"] == "VS-AUD-004")  # qty 46, price 129.00
    ssd = next(i for i in items if i["sku"] == "VS-STR-007")  # qty 52, price 169.00

    # Sale 1: Paid via ABA with custom paid_at and 10% discount (Customer A buys Keyboard)
    custom_paid_at = "2026-12-10T08:30:00Z"
    s1 = sales_client.post(
        "/api/sales",
        headers=admin_hdr,
        json={
            "customer_id": cust_a["id"],
            "items": [{"item_id": kb["id"], "quantity": 2, "unit_price": "100.00"}],
            "has_discount": True,
            "discount_type": "percent",
            "discount_value": "10",
            "payment_method": "ABA",
            "payment_status": "paid",
            "paid_at": custom_paid_at,
            "payment_reference": "ABA-2026-001",
        },
    ).json()
    assert s1["payment_status"] == "paid"
    assert s1["paid_at"].startswith("2026-12-10T08:30:00")
    assert s1["total_amount"] == 180.00

    # Sale 2: Unpaid initially (Customer B buys Keyboard + SSD, no discount)
    s2 = sales_client.post(
        "/api/sales",
        headers=admin_hdr,
        json={
            "customer_id": cust_b["id"],
            "items": [
                {"item_id": kb["id"], "quantity": 1, "unit_price": "120.00"},
                {"item_id": ssd["id"], "quantity": 1, "unit_price": "180.00"},
            ],
            "has_discount": False,
            "payment_method": "Cash",
            "payment_status": "unpaid",
        },
    ).json()
    assert s2["payment_status"] == "unpaid"
    assert s2["paid_at"] is None
    assert s2["total_amount"] == 300.00

    # Sale 3: Walk-in paid via Wing with $15 fixed discount (SSD)
    s3 = sales_client.post(
        "/api/sales",
        headers=admin_hdr,
        json={
            "customer_id": None,
            "items": [{"item_id": ssd["id"], "quantity": 1, "unit_price": "165.00"}],
            "has_discount": True,
            "discount_type": "fixed",
            "discount_value": "15.00",
            "payment_method": "Wing",
            "payment_status": "paid",
        },
    ).json()
    assert s3["paid_at"] is not None
    assert s3["total_amount"] == 150.00

    # Sale 4: Custom "Other" method (Sathapana) unpaid
    s4 = sales_client.post(
        "/api/sales",
        headers=admin_hdr,
        json={
            "customer_id": cust_a["id"],
            "items": [{"item_id": ssd["id"], "quantity": 1, "unit_price": "100.00"}],
            "has_discount": False,
            "payment_method": "Sathapana Bank",
            "payment_status": "partial",
        },
    ).json()
    assert s4["payment_status"] == "partial"

    # Mark Sale 2 as Paid via ACLEDA with reference and custom timestamp
    pay_ts = "2026-12-12T14:15:00Z"
    paid_s2 = sales_client.patch(
        f"/api/sales/{s2['id']}/pay",
        headers=admin_hdr,
        json={
            "payment_method": "ACLEDA",
            "payment_reference": "ACL-998877",
            "paid_at": pay_ts,
        },
    )
    assert paid_s2.status_code == 200, paid_s2.text
    s2_updated = paid_s2.json()
    assert s2_updated["payment_status"] == "paid"
    assert s2_updated["payment_method"] == "ACLEDA"
    assert s2_updated["payment_reference"] == "ACL-998877"
    assert s2_updated["paid_at"].startswith("2026-12-12T14:15:00")

    # Trying to pay an already-paid sale fails with 400
    assert (
        sales_client.patch(
            f"/api/sales/{s2['id']}/pay",
            headers=admin_hdr,
            json={"payment_method": "Cash"},
        ).status_code
        == 400
    )

    # Customer with sales cannot be deleted (409 Conflict)
    assert (
        sales_client.delete(f"/api/customers/{cust_a['id']}", headers=admin_hdr).status_code
        == 409
    )

    # --- Filtering tests on GET /api/sales ---
    # By payment_method=ABA
    aba_res = sales_client.get("/api/sales", params={"payment_method": "ABA"}, headers=admin_hdr).json()
    assert aba_res["total"] == 1
    assert aba_res["sales"][0]["id"] == s1["id"]

    # By payment_method=Other matches custom 'Sathapana Bank'
    other_res = sales_client.get("/api/sales", params={"payment_method": "Other"}, headers=admin_hdr).json()
    assert other_res["total"] == 1
    assert other_res["sales"][0]["id"] == s4["id"]

    # By has_discount=true vs has_discount=false
    disc_true = sales_client.get("/api/sales", params={"has_discount": "true"}, headers=admin_hdr).json()
    assert disc_true["total"] == 2
    assert {s["id"] for s in disc_true["sales"]} == {s1["id"], s3["id"]}

    disc_false = sales_client.get("/api/sales", params={"has_discount": "false"}, headers=admin_hdr).json()
    assert disc_false["total"] == 2
    assert {s["id"] for s in disc_false["sales"]} == {s2["id"], s4["id"]}

    # By customer_id (specific + Walk-in via customer_id=0)
    cust_a_sales = sales_client.get("/api/sales", params={"customer_id": cust_a["id"]}, headers=admin_hdr).json()
    assert cust_a_sales["total"] == 2
    walkin_sales = sales_client.get("/api/sales", params={"customer_id": 0}, headers=admin_hdr).json()
    assert walkin_sales["total"] == 1
    assert walkin_sales["sales"][0]["id"] == s3["id"]

    # By payment_status=partial
    partial_sales = sales_client.get("/api/sales", params={"payment_status": "partial"}, headers=admin_hdr).json()
    assert partial_sales["total"] == 1
    assert partial_sales["sales"][0]["id"] == s4["id"]

    # By item_id
    kb_sales = sales_client.get("/api/sales", params={"item_id": kb["id"]}, headers=admin_hdr).json()
    assert kb_sales["total"] == 2

    # By date range (today matches all newly created sales)
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    today_sales = sales_client.get(
        "/api/sales",
        params={"date_from": today_str, "date_to": today_str},
        headers=admin_hdr,
    ).json()
    assert today_sales["total"] == 4

    # Invalid date range returns 400
    assert (
        sales_client.get(
            "/api/sales",
            params={"date_from": "2026-12-20", "date_to": "2026-12-01"},
            headers=admin_hdr,
        ).status_code
        == 400
    )

    # --- Product Buyer Lookup: GET /api/items/{id}/sales ---
    buyers_resp = sales_client.get(f"/api/items/{kb['id']}/sales", headers=admin_hdr)
    assert buyers_resp.status_code == 200, buyers_resp.text
    bdata = buyers_resp.json()
    assert bdata["item_id"] == kb["id"]
    assert bdata["total_units_sold"] == 3  # 2 from s1 + 1 from s2
    assert bdata["total_sales_count"] == 2
    assert bdata["total_revenue"] == 300.00  # 180.00 (s1 after 10% disc) + 120.00 (s2 line)

    by_invoice = {row["invoice_no"]: row for row in bdata["sales"]}
    row_s1 = by_invoice[s1["invoice_no"]]
    assert row_s1["customer_name"] == "Dara Pich"
    assert row_s1["customer_phone"] == "012-111-222"
    assert row_s1["quantity_sold"] == 2
    assert row_s1["unit_price"] == 100.00
    assert row_s1["has_discount"] is True
    assert row_s1["discount_amount"] == 20.00
    assert row_s1["final_paid_amount"] == 180.00
    assert row_s1["payment_method"] == "ABA"
    assert row_s1["paid_at"].startswith("2026-12-10T08:30:00")

    row_s2 = by_invoice[s2["invoice_no"]]
    assert row_s2["customer_name"] == "Bopha Kim"
    assert row_s2["customer_phone"] == "016-333-444"
    assert row_s2["has_discount"] is False
    assert row_s2["payment_method"] == "ACLEDA"
    assert row_s2["paid_at"].startswith("2026-12-12T14:15:00")

    assert sales_client.get("/api/items/999999/sales", headers=admin_hdr).status_code == 404

    # --- Dashboard & Reports Sales Summary by Payment Method ---
    dash = sales_client.get("/api/dashboard/overview", headers=admin_hdr).json()
    ss = dash["sales_summary"]
    assert ss["total_sales_count"] == 4
    assert ss["paid_sales_count"] == 3
    assert ss["partial_sales_count"] == 1
    assert ss["total_discounts_given"] == 35.00  # 20.00 + 15.00
    assert ss["payment_totals"]["ABA"] == 180.00
    assert ss["payment_totals"]["ACLEDA"] == 300.00
    assert ss["payment_totals"]["Wing"] == 150.00
    assert ss["payment_totals"]["Sathapana Bank"] == 100.00

    rep = sales_client.get("/api/reports/sales", headers=admin_hdr)
    assert rep.status_code == 200
    assert rep.json()["summary"]["total_discounts_given"] == 35.00

    rep_csv = sales_client.get("/api/reports/sales/csv", headers=admin_hdr)
    assert rep_csv.status_code == 200
    assert s1["invoice_no"] in rep_csv.text
    assert "Dara Pich" in rep_csv.text

    # --- Full Backup (JSON + CSV ZIP), Clear Data & Restore ---
    json_bkp = sales_client.get("/api/settings/backup/json", headers=admin_hdr)
    assert json_bkp.status_code == 200
    bkp_data = json_bkp.json()
    assert bkp_data["counts"]["customers"] == 2
    assert bkp_data["counts"]["sales"] == 4
    assert bkp_data["counts"]["sale_items"] == 5

    zip_bkp = sales_client.get("/api/settings/backup/csv", headers=admin_hdr)
    assert zip_bkp.status_code == 200
    with zipfile.ZipFile(io.BytesIO(zip_bkp.content)) as zf:
        names = set(zf.namelist())
        assert {"customers.csv", "sales.csv", "sale_items.csv"} <= names

    # Clear Beta Data clears customers, sales, sale_items cleanly
    cleared = sales_client.post(
        "/api/settings/clear-data",
        headers=admin_hdr,
        json={"confirmation": "CLEAR"},
    )
    assert cleared.status_code == 200, cleared.text
    c_body = cleared.json()
    assert c_body["deleted_customers"] == 2
    assert c_body["deleted_sales"] == 4
    assert c_body["deleted_sale_items"] == 5

    empty_summary = sales_client.get("/api/settings/data-summary", headers=admin_hdr).json()
    assert empty_summary["is_empty"] is True
    assert empty_summary["customers_count"] == 0
    assert empty_summary["sales_count"] == 0

    # Restore from JSON backup restores customers, sales, and sale_items
    restored = sales_client.post(
        "/api/settings/restore/json",
        headers=admin_hdr,
        files={"file": ("backup.json", json_bkp.content, "application/json")},
    )
    assert restored.status_code == 200, restored.text
    r_body = restored.json()
    assert r_body["restored_customers"] == 2
    assert r_body["restored_sales"] == 4
    assert r_body["restored_sale_items"] == 5

    after_restore_buyers = sales_client.get(f"/api/items/{kb['id']}/sales", headers=admin_hdr).json()
    assert after_restore_buyers["total_sales_count"] == 2


def test_delivery_tracking_defaults_fee_math_patch_filters_buyers_and_backup(
    sales_client: TestClient,
):
    seed_database(reset=True)
    admin_hdr = _auth_header(sales_client, "admin@voltstock.io", "Admin123!")

    customer = sales_client.post(
        "/api/customers",
        headers=admin_hdr,
        json={
            "name": "Rithy Meas",
            "phone": "077-888-999",
            "address": "No. 45, Street 271, Tuol Kork, Phnom Penh",
        },
    ).json()

    items = sales_client.get("/api/items", headers=admin_hdr).json()["items"]
    kb = next(i for i in items if i["sku"] == "VS-AUD-004")

    # 1. Self Pickup defaults -> delivery_status='picked_up', delivered_at auto-set, delivery_fee=0
    pickup_sale = sales_client.post(
        "/api/sales",
        headers=admin_hdr,
        json={
            "customer_id": customer["id"],
            "items": [{"item_id": kb["id"], "quantity": 1, "unit_price": "100.00"}],
            "payment_method": "Cash",
            "payment_status": "paid",
            "delivery_by": "Self Pickup",
        },
    )
    assert pickup_sale.status_code == 201, pickup_sale.text
    p_data = pickup_sale.json()
    assert p_data["delivery_by"] == "Self Pickup"
    assert p_data["delivery_status"] == "picked_up"
    assert p_data["delivered_at"] is not None
    assert p_data["delivery_fee"] == 0.00
    assert p_data["total_amount"] == 100.00

    # 2. Customer-paid delivery fee + discount -> total = 100 - 10 + 3.50 = 93.50; address auto-filled
    vet_sale = sales_client.post(
        "/api/sales",
        headers=admin_hdr,
        json={
            "customer_id": customer["id"],
            "items": [{"item_id": kb["id"], "quantity": 1, "unit_price": "100.00"}],
            "has_discount": True,
            "discount_type": "percent",
            "discount_value": "10",
            "payment_method": "ABA",
            "payment_status": "paid",
            "delivery_by": "Virak Buntham (VET)",
            "delivery_fee": "3.50",
            "delivery_fee_paid_by": "customer",
            "delivery_status": "pending",
        },
    )
    assert vet_sale.status_code == 201, vet_sale.text
    v_data = vet_sale.json()
    assert v_data["delivery_by"] == "Virak Buntham (VET)"
    assert v_data["delivery_address"] == "No. 45, Street 271, Tuol Kork, Phnom Penh"
    assert v_data["delivery_fee"] == 3.50
    assert v_data["delivery_fee_paid_by"] == "customer"
    assert v_data["delivery_status"] == "pending"
    assert v_data["delivered_at"] is None
    assert v_data["total_amount"] == 93.50

    # 3. Free Delivery (shop_free) -> fee recorded as 4.00, NOT added to customer total (100 - 15 = 85.00)
    free_sale = sales_client.post(
        "/api/sales",
        headers=admin_hdr,
        json={
            "customer_id": customer["id"],
            "items": [{"item_id": kb["id"], "quantity": 1, "unit_price": "100.00"}],
            "has_discount": True,
            "discount_type": "fixed",
            "discount_value": "15.00",
            "payment_method": "KHQR",
            "payment_status": "paid",
            "delivery_by": "GrabExpress",
            "delivery_contact": "Driver Visal (015-222-333)",
            "delivery_address": "Aeon Mall Sen Sok, Phnom Penh",
            "delivery_fee": "4.00",
            "delivery_fee_paid_by": "shop_free",
            "delivery_status": "shipped",
        },
    )
    assert free_sale.status_code == 201, free_sale.text
    f_data = free_sale.json()
    assert f_data["delivery_fee"] == 4.00
    assert f_data["delivery_fee_paid_by"] == "shop_free"
    assert f_data["delivery_address"] == "Aeon Mall Sen Sok, Phnom Penh"
    assert f_data["delivery_status"] == "shipped"
    assert f_data["delivered_at"] is None
    assert f_data["total_amount"] == 85.00

    # 4. PATCH /api/sales/{id}/delivery -> first add tracking # (shipped), then mark delivered (sets delivered_at)
    ship_patch = sales_client.patch(
        f"/api/sales/{v_data['id']}/delivery",
        headers=admin_hdr,
        json={
            "delivery_tracking_no": "VET-PP-99012",
            "delivery_contact": "VET Tuol Kork Branch",
            "delivery_status": "shipped",
        },
    )
    assert ship_patch.status_code == 200, ship_patch.text
    assert ship_patch.json()["delivery_tracking_no"] == "VET-PP-99012"
    assert ship_patch.json()["delivery_status"] == "shipped"
    assert ship_patch.json()["delivered_at"] is None

    deliv_patch = sales_client.patch(
        f"/api/sales/{v_data['id']}/delivery",
        headers=admin_hdr,
        json={"delivery_status": "delivered"},
    )
    assert deliv_patch.status_code == 200, deliv_patch.text
    deliv_body = deliv_patch.json()
    assert deliv_body["delivery_status"] == "delivered"
    assert deliv_body["delivered_at"] is not None
    assert deliv_body["delivery_tracking_no"] == "VET-PP-99012"

    # 5. Filtering by delivery_by and delivery_status
    by_vet = sales_client.get(
        "/api/sales",
        params={"delivery_by": "Virak Buntham (VET)"},
        headers=admin_hdr,
    ).json()
    assert by_vet["total"] == 1
    assert by_vet["sales"][0]["id"] == v_data["id"]

    by_shipped = sales_client.get(
        "/api/sales",
        params={"delivery_status": "shipped"},
        headers=admin_hdr,
    ).json()
    assert by_shipped["total"] == 1
    assert by_shipped["sales"][0]["id"] == f_data["id"]

    by_delivered = sales_client.get(
        "/api/sales",
        params={"delivery_status": "delivered"},
        headers=admin_hdr,
    ).json()
    assert by_delivered["total"] == 1
    assert by_delivered["sales"][0]["id"] == v_data["id"]

    all_sales = sales_client.get("/api/sales", headers=admin_hdr).json()
    assert all_sales["summary"]["total_delivery_fees"] == 7.50
    assert all_sales["summary"]["customer_delivery_fees"] == 3.50
    assert all_sales["summary"]["shop_free_delivery_fees"] == 4.00

    # 6. Product Buyer Lookup includes delivery fields
    buyers = sales_client.get(f"/api/items/{kb['id']}/sales", headers=admin_hdr).json()
    by_inv = {row["invoice_no"]: row for row in buyers["sales"]}
    vet_row = by_inv[v_data["invoice_no"]]
    assert vet_row["delivery_by"] == "Virak Buntham (VET)"
    assert vet_row["delivery_tracking_no"] == "VET-PP-99012"
    assert vet_row["delivery_contact"] == "VET Tuol Kork Branch"
    assert vet_row["delivery_fee"] == 3.50
    assert vet_row["delivery_status"] == "delivered"
    assert vet_row["delivered_at"] is not None

    # 7. Admin Full Backup JSON & CSV ZIP include delivery fields and round-trip cleanly on restore
    bkp_json = sales_client.get("/api/settings/backup/json", headers=admin_hdr)
    assert bkp_json.status_code == 200
    bkp_sales = {s["invoice_no"]: s for s in bkp_json.json()["data"]["sales"]}
    assert bkp_sales[v_data["invoice_no"]]["delivery_by"] == "Virak Buntham (VET)"
    assert bkp_sales[v_data["invoice_no"]]["delivery_tracking_no"] == "VET-PP-99012"
    assert bkp_sales[v_data["invoice_no"]]["delivery_fee"] == "3.50"
    assert bkp_sales[v_data["invoice_no"]]["delivery_status"] == "delivered"
    assert bkp_sales[v_data["invoice_no"]]["delivered_at"] is not None

    bkp_csv = sales_client.get("/api/settings/backup/csv", headers=admin_hdr)
    assert bkp_csv.status_code == 200
    with zipfile.ZipFile(io.BytesIO(bkp_csv.content)) as zf:
        sales_csv_text = zf.read("sales.csv").decode("utf-8")
        assert "delivery_by" in sales_csv_text
        assert "VET-PP-99012" in sales_csv_text

    # Wipe & restore -> verify delivery fields preserved
    assert (
        sales_client.post(
            "/api/settings/clear-data",
            headers=admin_hdr,
            json={"confirmation": "CLEAR"},
        ).status_code
        == 200
    )
    restore_resp = sales_client.post(
        "/api/settings/restore/json",
        headers=admin_hdr,
        files={"file": ("backup.json", bkp_json.content, "application/json")},
    )
    assert restore_resp.status_code == 200
    restored_vet = sales_client.get(
        "/api/sales",
        params={"delivery_by": "Virak Buntham (VET)"},
        headers=admin_hdr,
    ).json()["sales"][0]
    assert restored_vet["delivery_tracking_no"] == "VET-PP-99012"
    assert restored_vet["delivery_status"] == "delivered"
    assert restored_vet["delivered_at"] is not None
    assert restored_vet["delivery_fee"] == 3.50

    # 8. Regression checks: no duplicate delivery route & CSV export respects search filter
    delivery_routes = [
        r for r in app.routes if getattr(r, "path", None) == "/api/sales/{sale_id}/delivery"
    ]
    assert len(delivery_routes) == 1

    filtered_csv = sales_client.get(
        "/api/reports/sales/csv",
        params={"search": "VET-PP-99012"},
        headers=admin_hdr,
    )
    assert filtered_csv.status_code == 200
    csv_lines = [line for line in filtered_csv.text.strip().splitlines() if line.strip()]
    assert len(csv_lines) == 2  # header + 1 matching row
    assert "VET-PP-99012" in csv_lines[1]

