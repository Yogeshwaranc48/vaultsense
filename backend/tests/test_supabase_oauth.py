from datetime import datetime, timedelta, timezone
import jwt
from app.core import config, database


def _make_supabase_jwt(
    sub: str,
    email: str,
    full_name: str,
    avatar_url: str,
    secret: str,
    expired: bool = False,
) -> str:
    now = datetime.now(timezone.utc)
    exp = now - timedelta(minutes=5) if expired else now + timedelta(minutes=30)
    payload = {
        "sub": sub,
        "aud": "authenticated",
        "email": email,
        "email_confirmed_at": now.isoformat(),
        "user_metadata": {
            "full_name": full_name,
            "avatar_url": avatar_url,
            "email_verified": True,
        },
        "app_metadata": {"provider": "google"},
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    return jwt.encode(payload, secret, algorithm="HS256")


def test_supabase_google_oauth_register_repeat_login_and_isolation(client, test_env, monkeypatch):
    supa_secret = "test-supabase-jwt-secret-at-least-32-chars"
    monkeypatch.setenv("SUPABASE_JWT_SECRET", supa_secret)
    monkeypatch.setenv("SUPABASE_URL", "https://example-project.supabase.co")
    config.get_settings.cache_clear()

    supa_uid = "supa-google-uid-001"
    token = _make_supabase_jwt(
        sub=supa_uid,
        email="alex.google@gmail.com",
        full_name="Alex Kumar",
        avatar_url="https://lh3.googleusercontent.com/a/avatar123",
        secret=supa_secret,
    )

    # 1. Invalid token must fail
    bad = client.post("/api/auth/oauth/supabase", headers={"Authorization": "Bearer invalid.jwt.token"})
    assert bad.status_code == 401

    # 2. Expired Supabase token must fail
    exp_tok = _make_supabase_jwt(
        sub=supa_uid,
        email="alex.google@gmail.com",
        full_name="Alex Kumar",
        avatar_url="https://lh3.googleusercontent.com/a/avatar123",
        secret=supa_secret,
        expired=True,
    )
    exp_resp = client.post("/api/auth/oauth/supabase", headers={"Authorization": f"Bearer {exp_tok}"})
    assert exp_resp.status_code == 401

    # 3. First Google OAuth login creates user + profile + preferences with stable supabase_uid
    res1 = client.post("/api/auth/oauth/supabase", headers={"Authorization": f"Bearer {token}"})
    assert res1.status_code == 200, res1.text
    user1 = res1.json()["user"]
    csrf1 = res1.json()["csrf_token"]
    assert user1["user_id"] == supa_uid
    assert user1["email"] == "alex.google@gmail.com"
    assert user1["full_name"] == "Alex Kumar"
    assert user1["avatar_url"] == "https://lh3.googleusercontent.com/a/avatar123"

    # Protected routes work & user creates custom preference + transaction
    upd = client.patch(
        "/api/users/me",
        json={
            "full_name": "Alex K. Custom",
            "occupation": "Software Engineer",
            "preferences": {"exclude_transfers_from_expenses": False},
        },
        headers={"X-CSRF-Token": csrf1},
    )
    assert upd.status_code == 200

    tx_res = client.post(
        "/api/transactions",
        json={
            "transaction_date": "2026-12-10",
            "description": "UPI/SWIGGY/Lunch",
            "amount": 350.0,
            "transaction_type": "debit",
        },
        headers={"X-CSRF-Token": csrf1},
    )
    assert tx_res.status_code == 201

    # Logout clears cookies
    client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf1})
    assert client.get("/api/users/me").status_code == 401

    # 4. Repeated Google OAuth login preserves custom name, preferences & transactions without duplicating profiles
    res2 = client.post("/api/auth/oauth/supabase", headers={"Authorization": f"Bearer {token}"})
    assert res2.status_code == 200
    user2 = res2.json()["user"]
    assert user2["user_id"] == supa_uid
    assert user2["full_name"] == "Alex K. Custom"
    assert user2["occupation"] == "Software Engineer"
    assert user2["preferences"]["exclude_transfers_from_expenses"] is False

    active_db = database.db_manager.get_db()
    assert active_db.users.count_documents({"email": "alex.google@gmail.com"}) == 1
    assert active_db.user_profiles.count_documents({"user_id": supa_uid}) == 1
    assert client.get("/api/transactions").json()["total"] == 1

    # 5. Direct Bearer Supabase token verification works for protected route too
    client.cookies.clear()
    direct_me = client.get("/api/users/me", headers={"Authorization": f"Bearer {token}"})
    assert direct_me.status_code == 200
    assert direct_me.json()["user"]["user_id"] == supa_uid

    # 6. Local password login on a Google-only account fails cleanly
    pw_attempt = client.post(
        "/api/auth/login",
        json={"email": "alex.google@gmail.com", "password": "SomePassword123"},
    )
    assert pw_attempt.status_code == 401
    assert "Google" in pw_attempt.json()["error"]["message"]
