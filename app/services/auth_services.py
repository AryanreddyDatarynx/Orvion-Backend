from fastapi import HTTPException, status

from app.core.security import (
    create_access_token,
    hash_password,
    verify_password,
)
from app.repositories.user_repository import (
    create_user,
    get_user_by_email,
)
from app.schema.auth import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
)
from app.services.gamification_service import update_daily_login_streak


async def register_user(payload: RegisterRequest):
    email = payload.email.lower()

    existing_user = await get_user_by_email(email)

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered",
        )

    user = await create_user(
        name=payload.name,
        email=email,
        hashed_password=hash_password(payload.password),
    )

    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered",
        )

    return user


async def login_user(payload: LoginRequest):
    email = payload.email.lower()

    user = await get_user_by_email(email)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid email or password",
        )

    if not verify_password(payload.password, user["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid email or password",
        )

    await update_daily_login_streak(str(user["_id"]))

    access_token = create_access_token(
        data={
            "sub": str(user["_id"]),
            "email": user["email"],
        }
    )

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
    )