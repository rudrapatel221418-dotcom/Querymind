"""Authentication routes for QueryMind (Phase 12)."""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials

from app.api.dependencies import bearer_scheme, get_current_user
from app.api.schemas import (
    LoginRequest,
    RegisterRequest,
    RegisterResponse,
    TokenResponse,
)
from app.security.auth_handler import (
    UserAccount,
    authenticate_user,
    create_access_token,
    register_user,
    revoke_token,
)


router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest) -> RegisterResponse:
    """Register a new user account with password policy validation."""
    try:
        user = register_user(
            username=payload.username,
            password=payload.password,
            full_name=payload.full_name,
            role=payload.role,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return RegisterResponse(
        username=user.username,
        role=user.role,
        full_name=user.full_name,
        message="User registered successfully.",
    )


@router.post("/logout")
def logout(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    current_user: UserAccount = Depends(get_current_user),
) -> dict:
    """Revoke the current Bearer token so it can no longer be used."""
    revoke_token(credentials.credentials)
    return {"message": f"User '{current_user.username}' logged out successfully."}


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest) -> TokenResponse:
    """Authenticate a user and return a signed Bearer token."""
    user = authenticate_user(payload.username, payload.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
        )

    token = create_access_token(user)
    return TokenResponse(
        access_token=token,
        username=user.username,
        role=user.role,
        full_name=user.full_name,
    )


@router.get("/me")
def get_me(current_user: UserAccount = Depends(get_current_user)) -> dict:
    """Return the currently authenticated user's profile and role."""
    return {
        "username": current_user.username,
        "role": current_user.role,
        "full_name": current_user.full_name,
    }
