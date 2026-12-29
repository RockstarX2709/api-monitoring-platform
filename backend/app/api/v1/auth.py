from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.security import create_access_token, get_password_hash, utc_now, verify_password
from app.db.database import get_db
from app.models.models import (
    CircuitState,
    EndpointStatus,
    MonitorEndpoint,
    MonitoringConfig,
    User,
    UserPreference,
)
from app.models.schemas import (
    PasswordChangeRequest,
    Token,
    UserCreate,
    UserLogin,
    UserProfileUpdate,
    UserResponse,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


async def _seed_demo_endpoints_if_empty(db: AsyncSession, user: User) -> None:
    count = (
        await db.execute(
            select(func.count(MonitorEndpoint.id)).where(MonitorEndpoint.user_id == user.id)
        )
    ).scalar() or 0
    if count > 0:
        return

    samples = [
        ("GitHub Public API", "https://api.github.com", 200, 60, 1000.0),
        ("HTTPBin Status 200", "https://httpbin.org/status/200", 200, 60, 1500.0),
        ("Cloudflare 1.1.1.1", "https://1.1.1.1", 200, 60, 800.0),
        ("JSONPlaceholder API", "https://jsonplaceholder.typicode.com/posts/1", 200, 60, 1000.0),
    ]
    now = utc_now()
    for name, url, expected_code, interval, degraded_ms in samples:
        ep = MonitorEndpoint(
            user_id=user.id,
            name=name,
            url=url,
            http_method="GET",
            expected_status_code=expected_code,
            check_interval_seconds=interval,
            timeout_seconds=10.0,
            degraded_threshold_ms=degraded_ms,
            is_active=True,
            current_status=EndpointStatus.PENDING,
            circuit_state=CircuitState.CLOSED,
            next_check_at=now,
            uptime_percentage_24h=100.0,
        )
        db.add(ep)
        await db.flush()
        db.add(MonitoringConfig(endpoint_id=ep.id))
    await db.commit()


@router.post("/register", response_model=Token, status_code=status.HTTP_201_CREATED)
async def register(payload: UserCreate, db: AsyncSession = Depends(get_db)):
    email = payload.email.lower().strip()
    existing = (
        await db.execute(select(User).where(User.email == email))
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Account with this email already exists.",
        )

    user = User(
        email=email,
        hashed_password=get_password_hash(payload.password),
        full_name=(payload.full_name or email.split("@")[0].capitalize()).strip(),
        role="member",
        is_active=True,
    )
    db.add(user)
    await db.flush()
    db.add(UserPreference(user_id=user.id, alert_email=email))
    await db.commit()
    await db.refresh(user)

    token = create_access_token(subject=user.id)
    return Token(
        access_token=token,
        token_type="bearer",
        user=UserResponse.model_validate(user),
    )


@router.post("/login", response_model=Token)
async def login(credentials: UserLogin, db: AsyncSession = Depends(get_db)):
    email = credentials.email.lower().strip()
    user = (
        await db.execute(select(User).where(User.email == email))
    ).scalar_one_or_none()

    if not user or not verify_password(credentials.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled.",
        )

    token = create_access_token(subject=user.id)
    return Token(
        access_token=token,
        token_type="bearer",
        user=UserResponse.model_validate(user),
    )


@router.post("/demo", response_model=Token)
async def demo_login(db: AsyncSession = Depends(get_db)):
    """1-Click login as Demo SRE with isolated sample endpoints."""
    demo_email = "demo.engineer@observability.io"
    user = (
        await db.execute(select(User).where(User.email == demo_email))
    ).scalar_one_or_none()

    if not user:
        user = User(
            email=demo_email,
            hashed_password=get_password_hash("DemoSRE!2026"),
            full_name="Demo Site Reliability Engineer",
            role="member",
            is_active=True,
        )
        db.add(user)
        await db.flush()
        db.add(UserPreference(user_id=user.id, alert_email=demo_email))
        await db.commit()
        await db.refresh(user)

    await _seed_demo_endpoints_if_empty(db, user)

    token = create_access_token(subject=user.id)
    return Token(
        access_token=token,
        token_type="bearer",
        user=UserResponse.model_validate(user),
    )


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    return UserResponse.model_validate(current_user)


@router.patch("/me", response_model=UserResponse)
async def update_me(
    payload: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    current_user.updated_at = utc_now()
    await db.commit()
    await db.refresh(current_user)
    return UserResponse.model_validate(current_user)


@router.post("/change-password", status_code=status.HTTP_200_OK)
async def change_password(
    payload: PasswordChangeRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not verify_password(payload.current_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )
    current_user.hashed_password = get_password_hash(payload.new_password)
    current_user.updated_at = utc_now()
    await db.commit()
    return {"message": "Password updated successfully."}
