from datetime import timedelta
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.security import (
    verify_password,
    get_password_hash,
    create_access_token,
    get_current_token_payload,
)
from backend.app.database.session import get_db
from backend.app.models.user import User, CustomerProfile, MerchantProfile
from backend.app.schemas.auth import (
    LoginRequest,
    MerchantAccountCreate,
    Token,
    UserCreate,
    UserRead,
)

router = APIRouter()


def get_admin_user(
    payload: dict = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> User:
    subject = payload.get("sub")
    if not isinstance(subject, str) or not subject.isdigit():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token claims",
        )

    user = db.query(User).filter(User.id == int(subject)).first()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive or does not exist",
        )
    if user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator access is required.",
        )
    return user


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register_user(
    user_in: UserCreate,
    db: Session = Depends(get_db),
) -> Any:
    """Register a new user (customer or merchant) with hashed credentials."""
    existing_user = db.query(User).filter(User.email == user_in.email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A user with this email already exists.",
        )

    if user_in.role == "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator accounts cannot be created through public registration.",
        )
    if user_in.role == "merchant" and not settings.ALLOW_MERCHANT_REGISTRATION:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Merchant accounts must be provisioned by an administrator.",
        )

    role = user_in.role if user_in.role in ["customer", "merchant"] else "customer"
    user = User(
        email=user_in.email,
        hashed_password=get_password_hash(user_in.password),
        full_name=user_in.full_name,
        role=role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    if role == "customer":
        profile = CustomerProfile(user_id=user.id)
        db.add(profile)
        db.commit()
    elif role == "merchant":
        profile = MerchantProfile(user_id=user.id, store_name=f"{user.full_name}'s Store")
        db.add(profile)
        db.commit()

    return user


@router.post(
    "/merchants",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
)
def create_merchant_account(
    user_in: MerchantAccountCreate,
    db: Session = Depends(get_db),
    _admin: User = Depends(get_admin_user),
) -> User:
    if db.query(User).filter(User.email == user_in.email).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists.",
        )

    user = User(
        email=user_in.email,
        hashed_password=get_password_hash(user_in.password),
        full_name=user_in.full_name,
        role="merchant",
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists.",
        ) from exc
    db.add(
        MerchantProfile(
            user_id=user.id,
            store_name=user_in.store_name or f"{user.full_name}'s Store",
        )
    )
    db.commit()

    db.refresh(user)
    return user


@router.post("/login", response_model=Token)
def login(
    login_in: LoginRequest,
    db: Session = Depends(get_db),
) -> Any:
    """Authenticate user with email and password, returning signed JWT access token."""
    user = db.query(User).filter(User.email == login_in.email).first()
    if not user or not verify_password(login_in.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User account is inactive",
        )

    expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    token = create_access_token(
        subject=str(user.id),
        claims={"email": user.email, "role": user.role, "name": user.full_name},
        expires_delta=expires,
    )
    return Token(
        access_token=token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


@router.get("/me", response_model=UserRead)
def get_current_user_profile(
    payload: dict = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> Any:
    """Retrieve profile of currently authenticated user from token."""
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token claims",
        )
    user = db.query(User).filter(User.id == int(user_id)).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    return user
