"""Password hashing and JWT token utilities.

Note: we call `bcrypt` directly rather than going through `passlib`.
`passlib`'s bcrypt backend probes `bcrypt.__about__.__version__` to detect
the installed bcrypt version, an attribute that was removed in
bcrypt>=4.1, which raises AttributeError/ValueError on every hash/verify
call with modern bcrypt releases. Calling bcrypt directly avoids the
incompatibility entirely.
"""

from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
from jose import JWTError, jwt

from app.core.config import settings

# bcrypt has a hard 72-byte input limit; truncate defensively so very long
# passwords don't raise instead of just being (safely) truncated.
_MAX_PASSWORD_BYTES = 72


def _prepare_password(password: str) -> bytes:
    return password.encode("utf-8")[:_MAX_PASSWORD_BYTES]


def hash_password(password: str) -> str:
    hashed = bcrypt.hashpw(_prepare_password(password), bcrypt.gensalt())
    return hashed.decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(
            _prepare_password(plain_password), hashed_password.encode("utf-8")
        )
    except ValueError:
        return False


def create_access_token(subject: str, extra_claims: dict[str, Any] | None = None) -> str:

    """Create a signed JWT access token. `subject` is typically the user id (as string)."""
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.access_token_expire_minutes
    )
    to_encode: dict[str, Any] = {"sub": subject, "exp": expire}
    if extra_claims:
        to_encode.update(extra_claims)
    return jwt.encode(to_encode, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, Any] | None:
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        return payload
    except JWTError:
        return None
