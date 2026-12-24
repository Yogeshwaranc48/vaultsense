from datetime import datetime, timedelta, timezone
import jwt

from app.core.config import Settings, get_settings
from app.core.security import mask_sensitive_numbers
from tests.conftest import register_and_login


def test_register_login_refresh_and_logout(client):
    reg = register_and_login(client, "alice@vaultsense.in", "SecurePass123", "Alice Sharma")
    csrf = reg["csrf_token"]
    assert reg["user"]["email"] == "alice@vaultsense.in"

    # Protected route works with cookies
    me_resp = client.get("/api/users/me")
    assert me_resp.status_code == 200
    assert me_resp.json()["user"]["full_name"] == "Alice Sharma"

    # CSRF is required for state-changing requests
    bad_patch = client.patch("/api/users/me", json={"full_name": "Alice Modified"})
    assert bad_patch.status_code == 403

    good_patch = client.patch(
        "/api/users/me",
        json={"full_name": "Alice S."},
        headers={"X-CSRF-Token": csrf},
    )
    assert good_patch.status_code == 200
    assert good_patch.json()["user"]["full_name"] == "Alice S."

    # Refresh token rotation
    ref_resp = client.post("/api/auth/refresh", headers={"X-CSRF-Token": csrf})
    assert ref_resp.status_code == 200
    new_csrf = ref_resp.json()["csrf_token"]
    assert new_csrf != csrf

    # Logout clears session
    out_resp = client.post("/api/auth/logout", headers={"X-CSRF-Token": new_csrf})
    assert out_resp.status_code == 200

    unauth = client.get("/api/users/me")
    assert unauth.status_code == 401


def test_invalid_credentials_and_rate_limiting(client):
    register_and_login(client, "bob@vaultsense.in", "BobPass123", "Bob")
    client.post("/api/auth/logout", headers={"X-CSRF-Token": client.cookies.get("vs_csrf_token", "")})

    settings = get_settings()
    for _ in range(settings.AUTH_RATE_LIMIT_MAX_ATTEMPTS):
        r = client.post("/api/auth/login", json={"email": "bob@vaultsense.in", "password": "WrongPassword1"})
        assert r.status_code == 401

    blocked = client.post("/api/auth/login", json={"email": "bob@vaultsense.in", "password": "BobPass123"})
    assert blocked.status_code == 429


def test_expired_access_token_rejected(client):
    settings = get_settings()
    expired_payload = {
        "sub": "fake-user",
        "email": "x@y.com",
        "type": "access",
        "iat": int((datetime.now(timezone.utc) - timedelta(hours=2)).timestamp()),
        "exp": int((datetime.now(timezone.utc) - timedelta(hours=1)).timestamp()),
    }
    expired_tok = jwt.encode(expired_payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    resp = client.get("/api/users/me", headers={"Authorization": f"Bearer {expired_tok}"})
    assert resp.status_code == 401


def test_cross_user_isolation(client, test_env):
    # User A creates a manual transaction and budget
    reg_a = register_and_login(client, "usera@vaultsense.in", "UserAPass123", "User A")
    csrf_a = reg_a["csrf_token"]

    tx_resp = client.post(
        "/api/transactions",
        json={
            "transaction_date": "2026-11-10",
            "description": "UPI/SWIGGY/Dinner Order",
            "amount": 550.0,
            "transaction_type": "debit",
        },
        headers={"X-CSRF-Token": csrf_a},
    )
    assert tx_resp.status_code == 201
    tx_id = tx_resp.json()["transaction"]["transaction_id"]

    b_resp = client.post(
        "/api/budgets",
        json={"category": "Food & Dining", "month": "2026-11", "limit_amount": 5000},
        headers={"X-CSRF-Token": csrf_a},
    )
    assert b_resp.status_code == 201
    budget_id = b_resp.json()["budget"]["budget_id"]

    client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf_a})

    # User B logs in and attempts to access User A's records
    reg_b = register_and_login(client, "userb@vaultsense.in", "UserBPass123", "User B")
    csrf_b = reg_b["csrf_token"]

    assert client.get(f"/api/transactions/{tx_id}").status_code == 404
    assert client.patch(
        f"/api/transactions/{tx_id}",
        json={"category": "Other"},
        headers={"X-CSRF-Token": csrf_b},
    ).status_code == 404
    assert client.delete(f"/api/transactions/{tx_id}", headers={"X-CSRF-Token": csrf_b}).status_code == 404
    assert client.delete(f"/api/budgets/{budget_id}", headers={"X-CSRF-Token": csrf_b}).status_code == 404
    assert client.get("/api/transactions").json()["total"] == 0


def test_account_number_masking_and_data_export_delete(client):
    masked = mask_sensitive_numbers("NEFT TO ACCT 12345678901234 REF 9988")
    assert "12345678901234" not in masked
    assert "XXXX1234" in masked

    reg = register_and_login(client, "export@vaultsense.in", "ExportPass123", "Exporter")
    csrf = reg["csrf_token"]

    exp = client.get("/api/users/export")
    assert exp.status_code == 200
    assert exp.json()["profile"]["email"] == "export@vaultsense.in"

    dele = client.delete("/api/users/me", headers={"X-CSRF-Token": csrf})
    assert dele.status_code == 200
    assert client.get("/api/users/me").status_code == 401


def test_vercel_cors_preflight_production_cookies_and_me_csrf(client):
    # Verify CORS preflight for Vercel deployment origins
    preflight = client.options(
        "/api/auth/register",
        headers={
            "Origin": "https://vaultsense-frontend.vercel.app",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Content-Type, X-CSRF-Token",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers.get("access-control-allow-origin") == "https://vaultsense-frontend.vercel.app"
    assert preflight.headers.get("access-control-allow-credentials") == "true"

    # Verify /api/users/me returns csrf_token for cross-origin reload restoration
    reg = register_and_login(client, "cors_csrf@vaultsense.in", "CorsCsrf123", "Cors Tester")
    me_resp = client.get("/api/users/me")
    assert me_resp.status_code == 200
    assert me_resp.json()["csrf_token"] == reg["csrf_token"]

    # Verify production defaults automatically enforce Secure + SameSite=None cookies & normalize origins
    prod_settings = Settings(
        APP_ENV="production",
        FRONTEND_URL="https://vaultsense-custom.example.com/",
        CORS_ORIGINS="http://localhost:5173/",
    )
    assert prod_settings.effective_cookie_secure is True
    assert prod_settings.effective_cookie_samesite == "none"
    assert "https://vaultsense-custom.example.com" in prod_settings.cors_origin_list
    assert "http://localhost:5173" in prod_settings.cors_origin_list
