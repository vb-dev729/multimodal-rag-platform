
import os
from pathlib import Path

from dotenv import load_dotenv
from supabase import create_client, Client

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials


# ==========================================
# LOAD ENVIRONMENT VARIABLES
# ==========================================

# auth_service.py is inside backend/app/services/
# parents[0] = services
# parents[1] = app
# parents[2] = backend

ENV_PATH = Path(__file__).resolve().parents[2] / ".env"

load_dotenv(ENV_PATH)

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")


if not SUPABASE_URL or not SUPABASE_KEY:
    raise ValueError(
        "SUPABASE_URL or SUPABASE_KEY is missing from backend/.env"
    )


# ==========================================
# INITIALIZE SUPABASE CLIENT
# ==========================================

supabase: Client = create_client(
    SUPABASE_URL,
    SUPABASE_KEY
)


# ==========================================
# HTTP BEARER AUTHENTICATION
# ==========================================

security = HTTPBearer(auto_error=False)


# ==========================================
# AUTHENTICATION SERVICE
# ==========================================

class AuthService:

    @staticmethod
    def signup(email: str, password: str):

        try:
            response = supabase.auth.sign_up({
                "email": email,
                "password": password
            })

            return response

        except Exception:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Registration failed. Please check your details and try again."
            )

    @staticmethod
    def login(email: str, password: str):

        try:
            response = supabase.auth.sign_in_with_password({
                "email": email,
                "password": password
            })

            return response

        except Exception:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password."
            )

    @staticmethod
    def verify_token(access_token: str):

        try:
            response = supabase.auth.get_user(access_token)

            return response.user

        except Exception:
            return None


# ==========================================
# GET CURRENT AUTHENTICATED USER
# ==========================================

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):

    # Check whether Authorization header exists
    if credentials is None:

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token is missing.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    # Extract access token
    access_token = credentials.credentials

    # Verify token using Supabase Auth
    user = AuthService.verify_token(access_token)

    if user is None:

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    return user


def get_access_token(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> str:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token is missing.",
            headers={"WWW-Authenticate": "Bearer"}
        )
    return credentials.credentials
