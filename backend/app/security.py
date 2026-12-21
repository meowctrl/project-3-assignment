from datetime import datetime, timedelta, timezone

import jwt
from flask import current_app
from pwdlib import PasswordHash


ALGORITHM = "HS256"
password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    return password_hash.verify(password, hashed_password)


def create_access_token(user_id: int) -> str:
    expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=current_app.config["ACCESS_TOKEN_MINUTES"]
    )
    return jwt.encode(
        {"sub": str(user_id), "exp": expires_at},
        current_app.config["SECRET_KEY"],
        algorithm=ALGORITHM,
    )
