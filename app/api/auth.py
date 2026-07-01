from fastapi import APIRouter, Depends, Request, status

from app.core.config import settings
from app.core.dependencies import get_current_user
from app.core.limiter import limiter
from app.schema.auth import RegisterRequest, LoginRequest, TokenResponse
from app.schema.user import UserResponse
from app.services.auth_services import register_user, login_user

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit(settings.AUTH_RATE_LIMIT)
async def register(request: Request, payload: RegisterRequest):
    return await register_user(payload)


@router.post(
    "/login",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
)
@limiter.limit(settings.AUTH_RATE_LIMIT)
async def login(request: Request, payload: LoginRequest):
    return await login_user(payload)


@router.get(
    "/me",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
)
async def get_me(current_user: dict = Depends(get_current_user)):
    return current_user