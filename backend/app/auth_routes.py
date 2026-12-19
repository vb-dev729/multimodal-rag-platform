from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, EmailStr, Field

from backend.app.services.auth_service import (
    AuthService,
    get_current_user
)


# ==========================================
# AUTHENTICATION ROUTER
# ==========================================

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)


# ==========================================
# REQUEST MODELS
# ==========================================

class SignupRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


# ==========================================
# FORMAT USER INFORMATION
# ==========================================

def format_user(user):

    return {
        "id": str(user.id),
        "email": user.email
    }


# ==========================================
# 1. SIGNUP
# ==========================================

@router.post("/signup")
def signup(data: SignupRequest):

    response = AuthService.signup(
        email=str(data.email),
        password=data.password
    )

    if response.user is None:

        raise HTTPException(
            status_code=400,
            detail="User registration failed."
        )

    result = {
        "message": "Registration successful.",
        "user": format_user(response.user)
    }

    if response.session:

        result["access_token"] = response.session.access_token
        result["refresh_token"] = response.session.refresh_token
        result["token_type"] = "bearer"

    else:

        result["message"] = (
            "Registration successful. "
            "Please verify your email before logging in."
        )

    return result


# ==========================================
# 2. LOGIN
# ==========================================

@router.post("/login")
def login(data: LoginRequest):

    response = AuthService.login(
        email=str(data.email),
        password=data.password
    )

    if response.session is None:

        raise HTTPException(
            status_code=401,
            detail="Login failed."
        )

    return {
        "message": "Login successful.",
        "access_token": response.session.access_token,
        "refresh_token": response.session.refresh_token,
        "token_type": "bearer",
        "user": format_user(response.user)
    }


# ==========================================
# 3. GET CURRENT AUTHENTICATED USER
# ==========================================

@router.get("/me")
def get_me(
    current_user=Depends(get_current_user)
):

    return {
        "message": "Authenticated successfully.",
        "user": format_user(current_user)
    }
