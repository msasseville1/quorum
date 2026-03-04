from datetime import datetime, timedelta, timezone

from jose import JWTError, jwt

from app.config import settings


def create_access_token(user_id: str, expiry_minutes: int | None = None) -> str:
    if expiry_minutes is None:
        expiry_minutes = settings.jwt_expiry_days * 24 * 60
    expire = datetime.now(timezone.utc) + timedelta(minutes=expiry_minutes)
    return jwt.encode(
        {"sub": str(user_id), "exp": expire},
        settings.secret_key,
        algorithm=settings.jwt_algorithm,
    )


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_algorithm])
    except JWTError as e:
        raise ValueError(f"Invalid token: {e}")
