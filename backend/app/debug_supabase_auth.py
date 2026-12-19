import requests

from backend.app.auth_service import (
    SUPABASE_URL,
    SUPABASE_KEY,
    supabase
)

print("1. Supabase URL:", SUPABASE_URL)
print("2. API key prefix:", SUPABASE_KEY[:15])

# Test Supabase Auth health endpoint
health_url = SUPABASE_URL.rstrip("/") + "/auth/v1/health"

try:
    response = requests.get(
        health_url,
        headers={
            "apikey": SUPABASE_KEY
        },
        timeout=15
    )

    print("\n3. Auth health test")
    print("Status:", response.status_code)
    print("Response:", response.text[:500])

except Exception as e:
    print("Health test error:", repr(e))


# Test authentication using Supabase SDK
try:
    print("\n4. Supabase SDK test")

    response = supabase.auth.sign_in_with_password({
        "email": "testuser@example.com",
        "password": "TestPassword123!"
    })

    print("Login successful!")

except Exception as e:
    print("SDK error type:", type(e).__name__)
    print("SDK error:", repr(e))

    for attr in ("message", "status", "code"):
        print(f"{attr}:", getattr(e, attr, None))