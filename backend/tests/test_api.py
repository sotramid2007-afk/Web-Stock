import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Point tests to an isolated SQLite database before importing app modules
_tmp_db = Path(__file__).resolve().parent.parent / "test_voltstock.db"
if _tmp_db.exists():
    _tmp_db.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_db.as_posix()}"

from app.main import app  # noqa: E402
from app.rate_limit import auth_rate_limiter  # noqa: E402
from seed import seed_database  # noqa: E402


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    auth_rate_limiter.reset()
    yield
    auth_rate_limiter.reset()


@pytest.fixture(scope="module")
def client():
    seed_database(reset=True)
    with TestClient(app) as c:
        yield c
    if _tmp_db.exists():
        try:
            _tmp_db.unlink()
        except PermissionError:
            pass


def _auth_header(client: TestClient, identifier: str, password: str) -> dict:
    resp = client.post(
        "/api/auth/login",
        json={"identifier": identifier, "password": password},
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_and_auth(client: TestClient):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    # Unauthenticated request rejected
    unauth = client.get("/api/dashboard/overview")
    assert unauth.status_code == 401

    admin_hdr = _auth_header(client, "admin@voltstock.io", "Admin123!")
    me = client.get("/api/auth/me", headers=admin_hdr)
    assert me.status_code == 200
    assert me.json()["role"] == "admin"


def test_dashboard_and_seeded_items(client: TestClient):
    admin_hdr = _auth_header(client, "admin@voltstock.io", "Admin123!")
    dash = client.get("/api/dashboard/overview", headers=admin_hdr)
    assert dash.status_code == 200
    data = dash.json()
    assert data["kpis"]["total_skus"] == 15
    assert data["kpis"]["out_of_stock_count"] == 2
    assert data["kpis"]["low_stock_count"] == 4
    assert len(data["stock_trends_30d"]) == 30
    assert len(data["category_distribution"]) == 6
    assert len(data["recent_movements"]) == 10


def test_rbac_staff_vs_admin(client: TestClient):
    staff_hdr = _auth_header(client, "staff@voltstock.io", "Staff123!")
    admin_hdr = _auth_header(client, "admin@voltstock.io", "Admin123!")

    # Staff cannot create category
    r = client.post(
        "/api/categories",
        headers=staff_hdr,
        json={"name": "Unauthorized Cat", "description": "Blocked"},
    )
    assert r.status_code == 403

    # Admin can create and delete category
    r = client.post(
        "/api/categories",
        headers=admin_hdr,
        json={"name": "Smart Home", "description": "IoT hubs and sensors"},
    )
    assert r.status_code == 201
    cat_id = r.json()["id"]

    # Staff cannot delete items
    items = client.get("/api/items", headers=staff_hdr).json()["items"]
    r_del = client.delete(f"/api/items/{items[0]['id']}", headers=staff_hdr)
    assert r_del.status_code == 403

    # Cleanup category as admin
    r_cat_del = client.delete(f"/api/categories/{cat_id}", headers=admin_hdr)
    assert r_cat_del.status_code == 204


def test_item_crud_and_stock_movements(client: TestClient):
    admin_hdr = _auth_header(client, "admin@voltstock.io", "Admin123!")
    cats = client.get("/api/categories", headers=admin_hdr).json()
    sups = client.get("/api/suppliers", headers=admin_hdr).json()

    # Create item
    create_resp = client.post(
        "/api/items",
        headers=admin_hdr,
        json={
            "sku": "VS-TST-999",
            "name": "Test Fiber Transceiver SFP+",
            "category_id": cats[0]["id"],
            "supplier_id": sups[0]["id"],
            "cost_price": "25.00",
            "selling_price": "49.50",
            "quantity": 10,
            "reorder_level": 5,
            "unit": "pcs",
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    item = create_resp.json()
    item_id = item["id"]
    assert item["stock_status"] == "in_stock"

    # Stock In (+15 -> 25)
    m_in = client.post(
        "/api/movements",
        headers=admin_hdr,
        json={
            "item_id": item_id,
            "movement_type": "stock_in",
            "quantity": 15,
            "note": "Test restock",
        },
    )
    assert m_in.status_code == 201
    assert m_in.json()["resulting_quantity"] == 25

    # Stock Out exceeding available stock fails with 400
    m_bad = client.post(
        "/api/movements",
        headers=admin_hdr,
        json={
            "item_id": item_id,
            "movement_type": "stock_out",
            "quantity": 999,
            "note": "Should fail",
        },
    )
    assert m_bad.status_code == 400

    # Stock Out (-22 -> 3, now low_stock)
    m_out = client.post(
        "/api/movements",
        headers=admin_hdr,
        json={
            "item_id": item_id,
            "movement_type": "stock_out",
            "quantity": 22,
            "note": "Dispatch order",
        },
    )
    assert m_out.status_code == 201
    assert m_out.json()["resulting_quantity"] == 3

    # Adjustment using audited target_quantity (3 -> 0)
    m_adj = client.post(
        "/api/movements",
        headers=admin_hdr,
        json={
            "item_id": item_id,
            "movement_type": "adjustment",
            "quantity": -3,
            "target_quantity": 0,
            "note": "Damaged units written off",
        },
    )
    assert m_adj.status_code == 201
    assert m_adj.json()["resulting_quantity"] == 0

    refreshed = client.get(f"/api/items/{item_id}", headers=admin_hdr).json()
    assert refreshed["quantity"] == 0
    assert refreshed["stock_status"] == "out_of_stock"

    # CSV export works
    csv_resp = client.get("/api/items/export/csv", headers=admin_hdr)
    assert csv_resp.status_code == 200
    assert "VS-TST-999" in csv_resp.text

    # Delete test item (has past movements -> safely soft-deleted / archived!)
    del_resp = client.delete(f"/api/items/{item_id}", headers=admin_hdr)
    assert del_resp.status_code == 200
    assert del_resp.json()["action"] == "archived"
    assert del_resp.json()["is_active"] is False


def test_alerts_and_reports(client: TestClient):
    admin_hdr = _auth_header(client, "admin@voltstock.io", "Admin123!")

    alerts = client.get("/api/reports/alerts", headers=admin_hdr)
    assert alerts.status_code == 200
    assert alerts.json()["total_alerts"] == 6

    val = client.get("/api/reports/valuation", headers=admin_hdr)
    assert val.status_code == 200
    assert val.json()["total_cost_value"] > 0
    assert val.json()["total_retail_value"] > val.json()["total_cost_value"]

    mov = client.get("/api/reports/movements", headers=admin_hdr)
    assert mov.status_code == 200
    assert mov.json()["summary"]["total_transactions"] >= 30


def test_scaling_query_aliases_report_data_and_bulk_import(client: TestClient):
    import io
    from openpyxl import Workbook

    admin_hdr = _auth_header(client, "admin@voltstock.io", "Admin123!")

    # Test query aliases (?page=1&limit=2&status=low)
    low_page = client.get("/api/items?page=1&limit=2&status=low", headers=admin_hdr)
    assert low_page.status_code == 200
    low_data = low_page.json()
    assert low_data["page_size"] == 2
    assert low_data["total"] == 4
    assert len(low_data["items"]) == 2
    assert all(i["stock_status"] == "low_stock" for i in low_data["items"])

    # Test unpaginated report-data endpoint for PDF/Print
    sheet = client.get("/api/items/report-data?status=low", headers=admin_hdr)
    assert sheet.status_code == 200
    sheet_data = sheet.json()
    assert sheet_data["summary"]["total_items"] == 4
    assert sheet_data["applied_filters"]["status"] == "Low Stock"
    assert len(sheet_data["items"]) == 4

    # Test CSV import template download
    tpl = client.get("/api/items/import/template", headers=admin_hdr)
    assert tpl.status_code == 200
    assert "sku,name,category,supplier" in tpl.text

    # Test bulk CSV import of 105 items (100+ scaling verification)
    csv_lines = ["sku,name,category,supplier,cost_price,selling_price,quantity,reorder_level,unit"]
    for idx in range(1, 106):
        csv_lines.append(
            f"VS-IMP-{idx:03d},Bulk Sensor Module #{idx},IoT Sensors,Apex Silicon Distribution,15.00,29.99,{idx % 25},10,pcs"
        )
    csv_payload = "\n".join(csv_lines).encode("utf-8")

    imp_csv = client.post(
        "/api/items/import",
        headers=admin_hdr,
        files={"file": ("bulk_105.csv", csv_payload, "text/csv")},
        data={"update_existing": "false"},
    )
    assert imp_csv.status_code == 200, imp_csv.text
    res = imp_csv.json()
    assert res["total_rows"] == 105
    assert res["created_count"] == 105
    assert res["skipped_count"] == 0
    assert "IoT Sensors" in res["auto_created_categories"]

    # Verify pagination at 50 and 100 items per page across 120 total items
    p50 = client.get("/api/items?page=2&page_size=50", headers=admin_hdr).json()
    assert p50["total"] == 120
    assert len(p50["items"]) == 50
    assert p50["total_pages"] == 3

    p100 = client.get("/api/items?page=1&page_size=100", headers=admin_hdr).json()
    assert len(p100["items"]) == 100

    # Verify unpaginated report-data returns all 120 items for multi-page A4 PDF
    full_sheet = client.get("/api/items/report-data", headers=admin_hdr).json()
    assert full_sheet["summary"]["total_items"] == 120
    assert len(full_sheet["items"]) == 120

    # Test Excel (.xlsx) bulk import with update_existing=true
    wb = Workbook()
    ws = wb.active
    ws.append(["SKU", "Item Name", "Category", "Supplier", "Cost Price", "Selling Price", "Quantity", "Reorder Level", "Unit"])
    ws.append(["VS-IMP-001", "Bulk Sensor Module #1 Rev B", "IoT Sensors", "Apex Silicon Distribution", 16.50, 32.00, 40, 10, "pcs"])
    ws.append(["VS-XLS-200", "Excel Imported Power Strip", "Power & Accessories", "VoltGrid Components Ltd.", 22.00, 45.00, 30, 8, "pcs"])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    imp_xlsx = client.post(
        "/api/items/import",
        headers=admin_hdr,
        files={
            "file": (
                "restock.xlsx",
                buf.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
        data={"update_existing": "true"},
    )
    assert imp_xlsx.status_code == 200, imp_xlsx.text
    xres = imp_xlsx.json()
    assert xres["created_count"] == 1
    assert xres["updated_count"] == 1
    assert xres["skipped_count"] == 0


def test_admin_clear_sample_data_and_id_reset(client: TestClient):
    staff_hdr = _auth_header(client, "staff@voltstock.io", "Staff123!")
    admin_hdr = _auth_header(client, "admin@voltstock.io", "Admin123!")

    # Staff is forbidden from accessing Data Management
    assert client.get("/api/settings/data-summary", headers=staff_hdr).status_code == 403
    assert (
        client.post(
            "/api/settings/clear-data",
            headers=staff_hdr,
            json={"confirmation": "CLEAR"},
        ).status_code
        == 403
    )

    # Wrong confirmation phrase is rejected
    bad_confirm = client.post(
        "/api/settings/clear-data",
        headers=admin_hdr,
        json={"confirmation": "clear"},
    )
    assert bad_confirm.status_code == 400

    # Admin confirms with exact 'CLEAR'
    clear_resp = client.post(
        "/api/settings/clear-data",
        headers=admin_hdr,
        json={"confirmation": "CLEAR", "remove_staff_users": False},
    )
    assert clear_resp.status_code == 200, clear_resp.text
    cleared = clear_resp.json()
    assert cleared["deleted_items"] > 0
    assert cleared["deleted_categories"] > 0
    assert cleared["deleted_suppliers"] > 0
    assert cleared["preserved_admin_users"] >= 1
    assert cleared["sequences_reset"] is True

    # Data summary confirms clean empty inventory while admin remains authenticated
    summary = client.get("/api/settings/data-summary", headers=admin_hdr).json()
    assert summary["is_empty"] is True
    assert summary["items_count"] == 0
    assert summary["movements_count"] == 0
    assert summary["categories_count"] == 0
    assert summary["suppliers_count"] == 0
    assert summary["admin_users_count"] >= 1

    # Dashboard & Reports gracefully handle empty state
    empty_dash = client.get("/api/dashboard/overview", headers=admin_hdr)
    assert empty_dash.status_code == 200
    assert empty_dash.json()["kpis"]["total_skus"] == 0

    # Auto-increment IDs reset cleanly to 1 on fresh inserts
    c1 = client.post(
        "/api/categories",
        headers=admin_hdr,
        json={"name": "Real Products", "description": "Production catalog"},
    )
    assert c1.status_code == 201
    assert c1.json()["id"] == 1

    s1 = client.post(
        "/api/suppliers",
        headers=admin_hdr,
        json={"name": "Real Vendor Co.", "contact_name": "Jordan Lee"},
    )
    assert s1.status_code == 201
    assert s1.json()["id"] == 1

    i1 = client.post(
        "/api/items",
        headers=admin_hdr,
        json={
            "sku": "REAL-001",
            "name": "Production Item One",
            "category_id": 1,
            "supplier_id": 1,
            "cost_price": "50.00",
            "selling_price": "89.00",
            "quantity": 12,
            "reorder_level": 5,
            "unit": "pcs",
        },
    )
    assert i1.status_code == 201
    assert i1.json()["id"] == 1

    movs = client.get("/api/movements", headers=admin_hdr).json()["movements"]
    assert len(movs) == 1
    assert movs[0]["id"] == 1


def test_passkey_webauthn_registration_login_and_management(client: TestClient):
    import hashlib
    import json
    import struct
    import cbor2
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec
    from webauthn.helpers import bytes_to_base64url

    admin_hdr = _auth_header(client, "admin@voltstock.io", "Admin123!")
    staff_hdr = _auth_header(client, "staff@voltstock.io", "Staff123!")

    # 1. Request registration options as Admin
    reg_opts_resp = client.post("/api/auth/passkeys/register/options", headers=admin_hdr)
    assert reg_opts_resp.status_code == 200, reg_opts_resp.text
    reg_payload = reg_opts_resp.json()
    challenge_id = reg_payload["challenge_id"]
    challenge_b64 = reg_payload["options"]["challenge"]
    assert reg_payload["options"]["rp"]["id"] == "localhost"

    # Build a real ECDSA P-256 WebAuthn authenticator keypair & "none" attestation
    priv_key = ec.generate_private_key(ec.SECP256R1())
    pub_nums = priv_key.public_key().public_numbers()
    cose_key = cbor2.dumps(
        {
            1: 2,  # kty: EC2
            3: -7,  # alg: ES256
            -1: 1,  # crv: P-256
            -2: pub_nums.x.to_bytes(32, "big"),
            -3: pub_nums.y.to_bytes(32, "big"),
        }
    )

    cred_id_bytes = b"voltstock-test-cred-0001"
    cred_id_b64 = bytes_to_base64url(cred_id_bytes)
    rp_id_hash = hashlib.sha256(b"localhost").digest()
    flags_at = bytes([0x45])  # UP | UV | AT
    sign_count_0 = struct.pack(">I", 0)
    aaguid = b"\x00" * 16
    cred_len = struct.pack(">H", len(cred_id_bytes))
    auth_data_reg = rp_id_hash + flags_at + sign_count_0 + aaguid + cred_len + cred_id_bytes + cose_key

    attestation_object = cbor2.dumps({"fmt": "none", "attStmt": {}, "authData": auth_data_reg})
    client_data_reg = json.dumps(
        {
            "type": "webauthn.create",
            "challenge": challenge_b64,
            "origin": "http://localhost:5173",
            "crossOrigin": False,
        }
    ).encode("utf-8")

    # 2. Verify registration
    reg_verify = client.post(
        "/api/auth/passkeys/register/verify",
        headers=admin_hdr,
        json={
            "challenge_id": challenge_id,
            "device_name": "Office PC - Windows Hello",
            "credential": {
                "id": cred_id_b64,
                "rawId": cred_id_b64,
                "type": "public-key",
                "response": {
                    "clientDataJSON": bytes_to_base64url(client_data_reg),
                    "attestationObject": bytes_to_base64url(attestation_object),
                },
            },
        },
    )
    assert reg_verify.status_code == 201, reg_verify.text
    created_pk = reg_verify.json()
    assert created_pk["device_name"] == "Office PC - Windows Hello"
    assert created_pk["sign_count"] == 0

    # Replay of same registration challenge must fail
    replay = client.post(
        "/api/auth/passkeys/register/verify",
        headers=admin_hdr,
        json={
            "challenge_id": challenge_id,
            "device_name": "Replay Attempt",
            "credential": {"id": cred_id_b64},
        },
    )
    assert replay.status_code == 400

    # 3. Request passwordless login options
    login_opts = client.post("/api/auth/passkeys/login/options", json={})
    assert login_opts.status_code == 200
    login_challenge_id = login_opts.json()["challenge_id"]
    login_challenge_b64 = login_opts.json()["options"]["challenge"]

    # Build a real cryptographically signed WebAuthn assertion (sign_count=3)
    flags_auth = bytes([0x05])  # UP | UV
    sign_count_3 = struct.pack(">I", 3)
    auth_data_login = rp_id_hash + flags_auth + sign_count_3
    client_data_login = json.dumps(
        {
            "type": "webauthn.get",
            "challenge": login_challenge_b64,
            "origin": "http://localhost:5173",
            "crossOrigin": False,
        }
    ).encode("utf-8")
    client_data_hash = hashlib.sha256(client_data_login).digest()
    signature = priv_key.sign(auth_data_login + client_data_hash, ec.ECDSA(hashes.SHA256()))

    # 4. Verify Passkey login -> returns JWT & updates sign_count to 3
    login_verify = client.post(
        "/api/auth/passkeys/login/verify",
        json={
            "challenge_id": login_challenge_id,
            "credential": {
                "id": cred_id_b64,
                "rawId": cred_id_b64,
                "type": "public-key",
                "response": {
                    "authenticatorData": bytes_to_base64url(auth_data_login),
                    "clientDataJSON": bytes_to_base64url(client_data_login),
                    "signature": bytes_to_base64url(signature),
                },
            },
        },
    )
    assert login_verify.status_code == 200, login_verify.text
    token_data = login_verify.json()
    assert token_data["user"]["email"] == "admin@voltstock.io"
    assert len(token_data["access_token"]) > 20

    # Verify issued JWT works and sign_count updated to 3
    jwt_hdr = {"Authorization": f"Bearer {token_data['access_token']}"}
    pk_list = client.get("/api/auth/passkeys", headers=jwt_hdr)
    assert pk_list.status_code == 200
    assert len(pk_list.json()) == 1
    assert pk_list.json()[0]["sign_count"] == 3

    # Staff cannot delete Admin's passkey
    assert (
        client.delete(f"/api/auth/passkeys/{created_pk['id']}", headers=staff_hdr).status_code
        == 404
    )

    # Admin removes own passkey cleanly
    assert (
        client.delete(f"/api/auth/passkeys/{created_pk['id']}", headers=jwt_hdr).status_code
        == 204
    )
    assert client.get("/api/auth/passkeys", headers=jwt_hdr).json() == []


def test_security_bad_inputs_xss_sqli_csv_injection_and_expired_jwt(client: TestClient):
    from datetime import timedelta
    from app.security import create_access_token

    seed_database(reset=True)
    admin_hdr = _auth_header(client, "admin@voltstock.io", "Admin123!")
    staff_hdr = _auth_header(client, "staff@voltstock.io", "Staff123!")

    # Security headers present
    health = client.get("/api/health")
    assert health.headers.get("x-content-type-options") == "nosniff"
    assert health.headers.get("x-frame-options") == "DENY"

    # Comprehensive Staff RBAC audit across ALL Admin-only endpoints
    cats = client.get("/api/categories", headers=admin_hdr).json()
    sups = client.get("/api/suppliers", headers=admin_hdr).json()
    items = client.get("/api/items", headers=admin_hdr).json()["items"]
    assert client.post("/api/categories", headers=staff_hdr, json={"name": "Blocked"}).status_code == 403
    assert client.put(f"/api/categories/{cats[0]['id']}", headers=staff_hdr, json={"name": "Blocked"}).status_code == 403
    assert client.delete(f"/api/categories/{cats[0]['id']}", headers=staff_hdr).status_code == 403
    assert client.post("/api/suppliers", headers=staff_hdr, json={"name": "Blocked", "contact_name": "X"}).status_code == 403
    assert client.put(f"/api/suppliers/{sups[0]['id']}", headers=staff_hdr, json={"name": "Blocked"}).status_code == 403
    assert client.delete(f"/api/suppliers/{sups[0]['id']}", headers=staff_hdr).status_code == 403
    assert client.delete(f"/api/items/{items[0]['id']}", headers=staff_hdr).status_code == 403
    assert client.get("/api/auth/users", headers=staff_hdr).status_code == 403
    assert client.get("/api/settings/data-summary", headers=staff_hdr).status_code == 403
    assert client.post("/api/settings/clear-data", headers=staff_hdr, json={"confirmation": "CLEAR"}).status_code == 403

    # Expired JWT rejected cleanly with 401 and leaves stock unchanged
    expired_token = create_access_token(subject="1", role="admin", expires_delta=timedelta(seconds=-5))
    exp_resp = client.get("/api/items", headers={"Authorization": f"Bearer {expired_token}"})
    assert exp_resp.status_code == 401

    # No 500s on bad inputs, missing fields, non-existent IDs, bad dates, whitespace-only updates
    assert client.get("/api/items/999999", headers=admin_hdr).status_code == 404
    assert client.get("/api/items/not-an-int", headers=admin_hdr).status_code == 422
    assert client.post("/api/items", headers=admin_hdr, json={}).status_code == 422
    assert client.put(f"/api/categories/{cats[0]['id']}", headers=admin_hdr, json={"name": "   "}).status_code == 422
    assert client.get("/api/movements?start_date=bad-date", headers=admin_hdr).status_code == 400
    assert client.get("/api/movements?start_date=2026-12-10&end_date=2026-12-01", headers=admin_hdr).status_code == 400
    assert client.get("/api/items?stock_status=invalid_state", headers=admin_hdr).status_code == 422

    # Block SVG upload (stored XSS) and fake PNG upload (HTML disguised as .png)
    svg_up = client.post(
        "/api/items/upload-image",
        headers=admin_hdr,
        files={"file": ("evil.svg", b"<svg onload=alert(1)></svg>", "image/svg+xml")},
    )
    assert svg_up.status_code == 400
    fake_png = client.post(
        "/api/items/upload-image",
        headers=admin_hdr,
        files={"file": ("evil.png", b"<html><script>alert(1)</script></html>", "image/png")},
    )
    assert fake_png.status_code == 400

    # Block javascript: URI in image_url
    bad_img = client.post(
        "/api/items",
        headers=admin_hdr,
        json={
            "sku": "VS-XSS-01",
            "name": "Bad Image URI Item",
            "category_id": cats[0]["id"],
            "supplier_id": sups[0]["id"],
            "cost_price": "10.00",
            "selling_price": "20.00",
            "quantity": 5,
            "reorder_level": 2,
            "unit": "pcs",
            "image_url": "javascript:alert(1)",
        },
    )
    assert bad_img.status_code == 422

    # Negative stock / invalid prices rejected cleanly
    neg_item = client.post(
        "/api/items",
        headers=admin_hdr,
        json={
            "sku": "VS-NEG-01",
            "name": "Negative Stock Item",
            "category_id": cats[0]["id"],
            "supplier_id": sups[0]["id"],
            "cost_price": "-5.00",
            "selling_price": "20.00",
            "quantity": -2,
            "reorder_level": 2,
            "unit": "pcs",
        },
    )
    assert neg_item.status_code == 422

    # CSV formula injection sanitization + SQLi special-character search safety
    formula_item = client.post(
        "/api/items",
        headers=admin_hdr,
        json={
            "sku": "VS-FRM-01",
            "name": "=HYPERLINK(\"http://evil\",\"100% USB_C\")",
            "category_id": cats[0]["id"],
            "supplier_id": sups[0]["id"],
            "cost_price": "12.00",
            "selling_price": "24.00",
            "quantity": 5,
            "reorder_level": 2,
            "unit": "pcs",
        },
    )
    assert formula_item.status_code == 201
    csv_out = client.get("/api/items/export/csv", headers=admin_hdr).text
    assert "'=HYPERLINK" in csv_out

    # Searching literal '100%' matches ONLY the item containing '100%', not every item
    pct_search = client.get("/api/items", params={"search": "100%"}, headers=admin_hdr).json()
    assert pct_search["total"] == 1
    assert pct_search["items"][0]["sku"] == "VS-FRM-01"

    # SQL injection payload in search never triggers 500 or leaks unauthorized rows
    sqli_search = client.get(
        "/api/items", params={"search": "' OR 1=1; DROP TABLE items; --"}, headers=admin_hdr
    )
    assert sqli_search.status_code == 200
    assert sqli_search.json()["total"] == 0


def test_login_rate_limiting_429(client: TestClient):
    from app.config import get_settings

    limit = get_settings().login_rate_limit_max
    for _ in range(limit):
        r = client.post(
            "/api/auth/login",
            json={"identifier": "admin@voltstock.io", "password": "wrong-password"},
        )
        assert r.status_code == 401

    blocked = client.post(
        "/api/auth/login",
        json={"identifier": "admin@voltstock.io", "password": "wrong-password"},
    )
    assert blocked.status_code == 429
    assert "retry-after" in blocked.headers


def test_atomic_concurrent_stock_movements_and_165_item_scaling(client: TestClient):
    from concurrent.futures import ThreadPoolExecutor

    seed_database(reset=True, extra_items=150)  # 165 total items!
    admin_hdr = _auth_header(client, "admin@voltstock.io", "Admin123!")

    # Verify 165 items pagination at 20, 50, 100
    p20 = client.get("/api/items?page=1&limit=20", headers=admin_hdr).json()
    assert p20["total"] == 165
    assert len(p20["items"]) == 20
    assert p20["total_pages"] == 9

    p100 = client.get("/api/items?page=2&limit=100", headers=admin_hdr).json()
    assert len(p100["items"]) == 65

    # Verify full unpaginated report-data totals accuracy across all 165 items
    report = client.get("/api/items/report-data", headers=admin_hdr).json()
    assert report["summary"]["total_items"] == 165
    expected_units = sum(i["quantity"] for i in report["items"])
    expected_cost = round(sum(i["cost_price"] * i["quantity"] for i in report["items"]), 2)
    assert report["summary"]["total_units"] == expected_units
    assert abs(report["summary"]["total_cost_value"] - expected_cost) < 0.02

    # Concurrent Stock-In & Stock-Out atomicity stress test on one target SKU
    target_item = p20["items"][0]
    item_id = target_item["id"]
    # Set target item to exact starting quantity = 20
    client.put(f"/api/items/{item_id}", headers=admin_hdr, json={"quantity": 20})

    def fire_move(idx: int):
        if idx % 2 == 0:
            # 8 concurrent Stock-In (+5 each = +40)
            return client.post(
                "/api/movements",
                headers=admin_hdr,
                json={"item_id": item_id, "movement_type": "stock_in", "quantity": 5, "note": f"Conc in {idx}"},
            ).status_code
        # 8 concurrent Stock-Out (-7 each; only some may succeed depending on race order, NEVER negative!)
        return client.post(
            "/api/movements",
            headers=admin_hdr,
            json={"item_id": item_id, "movement_type": "stock_out", "quantity": 7, "note": f"Conc out {idx}"},
        ).status_code

    with ThreadPoolExecutor(max_workers=8) as pool:
        codes = list(pool.map(fire_move, range(16)))

    assert all(c in (201, 400) for c in codes), f"Unexpected status codes: {codes}"

    final_item = client.get(f"/api/items/{item_id}", headers=admin_hdr).json()
    assert final_item["quantity"] >= 0

    # Verify exact mathematical reconciliation between starting qty (20) + succeeded movement deltas
    movs = client.get(f"/api/movements?item_id={item_id}&page_size=200", headers=admin_hdr).json()["movements"]
    conc_deltas = sum(m["quantity_change"] for m in movs if (m["note"] or "").startswith("Conc "))
    assert final_item["quantity"] == 20 + conc_deltas


def test_soft_delete_archive_restore_and_history_preservation(client: TestClient):
    seed_database(reset=True)
    admin_hdr = _auth_header(client, "admin@voltstock.io", "Admin123!")
    cats = client.get("/api/categories", headers=admin_hdr).json()
    sups = client.get("/api/suppliers", headers=admin_hdr).json()

    # 1. Unused item (qty=0, zero stock movements) is permanently deleted
    unused = client.post(
        "/api/items",
        headers=admin_hdr,
        json={
            "sku": "VS-UNUSED-01",
            "name": "Never Moved Draft Item",
            "category_id": cats[0]["id"],
            "supplier_id": sups[0]["id"],
            "cost_price": "10.00",
            "selling_price": "20.00",
            "quantity": 0,
            "reorder_level": 5,
            "unit": "pcs",
        },
    ).json()
    del_unused = client.delete(f"/api/items/{unused['id']}", headers=admin_hdr)
    assert del_unused.status_code == 200
    assert del_unused.json()["action"] == "deleted"
    assert client.get(f"/api/items/{unused['id']}", headers=admin_hdr).status_code == 404

    # 2. Item WITH past stock movements is archived (soft-deleted), preserving movements
    active_items = client.get("/api/items", headers=admin_hdr).json()["items"]
    lap = next(i for i in active_items if i["sku"] == "VS-LAP-001")
    del_lap = client.delete(f"/api/items/{lap['id']}", headers=admin_hdr)
    assert del_lap.status_code == 200
    assert del_lap.json()["action"] == "archived"

    # Excluded from default active catalog & Dashboard total_skus (15 -> 14)
    assert client.get("/api/dashboard/overview", headers=admin_hdr).json()["kpis"]["total_skus"] == 14
    active_skus = [i["sku"] for i in client.get("/api/items", headers=admin_hdr).json()["items"]]
    assert "VS-LAP-001" not in active_skus

    # Visible when archived_only=true
    archived_list = client.get("/api/items?archived_only=true", headers=admin_hdr).json()["items"]
    assert len(archived_list) == 1
    assert archived_list[0]["sku"] == "VS-LAP-001"
    assert archived_list[0]["is_active"] is False

    # Past stock movements are 100% preserved in reports with item_is_active=False
    mov_report = client.get("/api/reports/movements", headers=admin_hdr).json()
    lap_movs = [m for m in mov_report["movements"] if m["item_sku"] == "VS-LAP-001"]
    assert len(lap_movs) >= 1
    assert all(m["item_is_active"] is False for m in lap_movs)

    # Cannot record new movements on archived item
    blocked_move = client.post(
        "/api/movements",
        headers=admin_hdr,
        json={"item_id": lap["id"], "movement_type": "stock_in", "quantity": 5, "note": "Blocked"},
    )
    assert blocked_move.status_code == 400

    # Admin restores archived item cleanly
    restored = client.post(f"/api/items/{lap['id']}/restore", headers=admin_hdr)
    assert restored.status_code == 200
    assert restored.json()["is_active"] is True
    assert client.get("/api/dashboard/overview", headers=admin_hdr).json()["kpis"]["total_skus"] == 15


def test_admin_full_backup_json_csv_and_restore(client: TestClient):
    import io
    import zipfile

    seed_database(reset=True)
    admin_hdr = _auth_header(client, "admin@voltstock.io", "Admin123!")
    staff_hdr = _auth_header(client, "staff@voltstock.io", "Staff123!")

    # Staff is blocked from Backup & Restore endpoints
    assert client.get("/api/settings/backup/json", headers=staff_hdr).status_code == 403
    assert client.get("/api/settings/backup/csv", headers=staff_hdr).status_code == 403
    assert (
        client.post(
            "/api/settings/restore/json",
            headers=staff_hdr,
            files={"file": ("b.json", b"{}", "application/json")},
        ).status_code
        == 403
    )

    # Archive 1 item before backup so we verify archived status round-trips accurately
    first_item = client.get("/api/items", headers=admin_hdr).json()["items"][0]
    client.post(f"/api/items/{first_item['id']}/archive", headers=admin_hdr)

    # Download JSON full backup
    json_resp = client.get("/api/settings/backup/json", headers=admin_hdr)
    assert json_resp.status_code == 200
    assert "password_hash" not in json_resp.text
    backup_obj = json_resp.json()
    assert backup_obj["counts"]["items"] == 15
    assert backup_obj["counts"]["archived_items"] == 1
    assert backup_obj["counts"]["stock_movements"] == 33

    # Download CSV ZIP full backup
    zip_resp = client.get("/api/settings/backup/csv", headers=admin_hdr)
    assert zip_resp.status_code == 200
    with zipfile.ZipFile(io.BytesIO(zip_resp.content)) as zf:
        names = set(zf.namelist())
        assert {"categories.csv", "suppliers.csv", "items.csv", "stock_movements.csv", "users.csv"} <= names

    # Wipe database completely with CLEAR, then restore from JSON backup
    assert (
        client.post("/api/settings/clear-data", headers=admin_hdr, json={"confirmation": "CLEAR"}).status_code
        == 200
    )
    assert client.get("/api/settings/data-summary", headers=admin_hdr).json()["is_empty"] is True

    restore_resp = client.post(
        "/api/settings/restore/json",
        headers=admin_hdr,
        files={"file": ("voltstock-backup.json", json_resp.content, "application/json")},
    )
    assert restore_resp.status_code == 200, restore_resp.text
    r_data = restore_resp.json()
    assert r_data["restored_items"] == 15
    assert r_data["restored_movements"] == 33

    summary = client.get("/api/settings/data-summary", headers=admin_hdr).json()
    assert summary["items_count"] == 14
    assert summary["archived_items_count"] == 1


def test_production_hardening_docs_disabled_hsts_and_strict_cors():
    from app.config import Settings
    from app.main import create_app

    # Production requires JWT_SECRET >= 32 chars
    bad_secret_cfg = Settings(
        environment="production",
        secret_key="",
        cors_origins="https://inventory.example.com",
    )
    with pytest.raises(RuntimeError):
        _ = bad_secret_cfg.effective_secret_key

    # Production rejects wildcard CORS
    bad_cors_cfg = Settings(
        environment="production",
        secret_key="X" * 48,
        cors_origins="*",
    )
    with pytest.raises(RuntimeError):
        _ = bad_cors_cfg.cors_origins_list

    # Valid production app disables /docs, /redoc, /openapi.json and enforces HSTS
    prod_cfg = Settings(
        environment="production",
        JWT_SECRET="P" * 48,
        cors_origins="https://inventory.example.com",
        rp_id="inventory.example.com",
        origin="https://inventory.example.com",
    )
    assert prod_cfg.effective_secret_key == "P" * 48

    prod_app = create_app(prod_cfg)
    with TestClient(prod_app) as prod_client:
        assert prod_client.get("/docs").status_code == 404
        assert prod_client.get("/redoc").status_code == 404
        assert prod_client.get("/openapi.json").status_code == 404
        h = prod_client.get("/api/health")
        assert h.status_code == 200
        assert "max-age=31536000" in h.headers.get("strict-transport-security", "")
        assert h.headers.get("x-frame-options") == "DENY"


def test_render_postgres_url_normalization_env_alias_and_admin_bootstrap(monkeypatch):
    from app.config import Settings
    from app.database import SessionLocal
    from app.models import StockMovement, User
    from create_admin import ensure_initial_admin
    from sqlalchemy import delete

    # Real environment variable loading: ENV=production & Render postgres:// URL normalization
    monkeypatch.setenv("ENV", "production")
    monkeypatch.setenv("JWT_SECRET", "R" * 48)
    monkeypatch.setenv("DATABASE_URL", "postgres://user:pass@dpg-12345.oregon-postgres.render.com/voltstock")
    monkeypatch.setenv("CORS_ORIGINS", "https://voltstock.vercel.app")
    monkeypatch.setenv("RP_ID", "voltstock.vercel.app")
    monkeypatch.setenv("ORIGIN", "https://voltstock.vercel.app")

    env_cfg = Settings()
    assert env_cfg.is_production is True
    assert env_cfg.database_url == "postgresql+psycopg2://user:pass@dpg-12345.oregon-postgres.render.com/voltstock"

    # postgresql:// also normalizes to postgresql+psycopg2://
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@host:5432/db")
    pg_cfg = Settings()
    assert pg_cfg.database_url == "postgresql+psycopg2://user:pass@host:5432/db"

    # create_admin.py is idempotent: skips when an admin already exists, creates when empty
    assert ensure_initial_admin("extra", "extra@voltstock.io", "StrongPass123!") is False

    db = SessionLocal()
    try:
        db.execute(delete(StockMovement))
        db.execute(delete(User))
        db.commit()
    finally:
        db.close()

    assert ensure_initial_admin("prodadmin", "owner@voltstock.io", "StrongPass123!") is True
    assert ensure_initial_admin("prodadmin2", "owner2@voltstock.io", "StrongPass123!") is False


def test_neon_direct_url_health_probe_frontend_origin_and_boto3_s3(client: TestClient, monkeypatch):
    from unittest.mock import MagicMock
    from app.config import Settings
    from app.storage import delete_product_image, upload_product_image

    # 1. GET /health checks live DB connectivity
    h = client.get("/health")
    assert h.status_code == 200
    h_data = h.json()
    assert h_data["status"] == "ok"
    assert h_data["database"] == "connected"

    # 2. Neon pooled DATABASE_URL + unpooled DIRECT_URL + pool_recycle=280 + FRONTEND_ORIGIN
    monkeypatch.setenv("ENV", "production")
    monkeypatch.setenv("JWT_SECRET", "N" * 48)
    monkeypatch.setenv("DATABASE_URL", "postgres://u:p@ep-abc-pooler.aws.neon.tech/neondb?sslmode=require")
    monkeypatch.setenv("DIRECT_URL", "postgres://u:p@ep-abc.aws.neon.tech/neondb?sslmode=require")
    monkeypatch.setenv("FRONTEND_ORIGIN", "https://voltstock.vercel.app/")
    monkeypatch.setenv("RP_ID", "voltstock.vercel.app")

    neon_cfg = Settings()
    assert neon_cfg.database_url.startswith("postgresql+psycopg2://u:p@ep-abc-pooler")
    assert neon_cfg.alembic_database_url.startswith("postgresql+psycopg2://u:p@ep-abc.aws.neon.tech")
    assert neon_cfg.db_pool_recycle_seconds == 280
    assert neon_cfg.cors_origins_list == ["https://voltstock.vercel.app"]
    assert neon_cfg.webauthn_origins_list == ["https://voltstock.vercel.app"]

    # 3. boto3 S3-compatible Neon Object Storage upload & orphan delete
    s3_cfg = Settings(
        s3_endpoint_url="https://storage.neon.tech",
        s3_bucket="voltstock-images",
        s3_access_key_id="AKIA_TEST",
        s3_secret_access_key="SECRET_TEST",
        s3_region="auto",
        s3_public_base_url="https://pub-demo.storage.neon.tech",
    )
    assert s3_cfg.is_s3_configured is True

    fake_s3 = MagicMock()
    monkeypatch.setattr("app.storage._create_s3_client", lambda _cfg: fake_s3)

    png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    url = upload_product_image(".png", png_bytes, cfg=s3_cfg)
    assert url.startswith("https://pub-demo.storage.neon.tech/products/")
    assert url.endswith(".png")
    fake_s3.put_object.assert_called_once()
    put_kwargs = fake_s3.put_object.call_args.kwargs
    assert put_kwargs["Bucket"] == "voltstock-images"
    assert put_kwargs["ContentType"] == "image/png"

    delete_product_image(url, cfg=s3_cfg)
    fake_s3.delete_object.assert_called_once()
    assert fake_s3.delete_object.call_args.kwargs["Bucket"] == "voltstock-images"
    assert fake_s3.delete_object.call_args.kwargs["Key"].startswith("products/")
