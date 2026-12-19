from backend.app.auth_service import supabase

try:
    response = supabase.auth.get_session()

    print("Supabase client initialized successfully!")

except Exception as e:
    print("Connection test failed:", e)