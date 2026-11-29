"""Login with JWT tokens, roles (dispatcher/admin), and a per-user rate limit."""
import secrets
import time
from datetime import datetime, timedelta, timezone

import jwt
import redis
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from src import config
from src.cache import _redis

# Demo accounts: username -> (password from .env, role)
USERS = {
    "dispatcher": (config.DISPATCHER_PASSWORD, "dispatcher"),
    "admin": (config.ADMIN_PASSWORD, "admin"),
}
TOKEN_MINUTES = 60
CHATS_PER_MINUTE = 10

# Reads the "Authorization: Bearer <token>" header
bearer = HTTPBearer()


# Check username/password and return a signed token saying who you are and your role
def create_token(username: str, password: str) -> str:
    expected, role = USERS.get(username, (None, None))
    # compare_digest takes the same time for close and wrong guesses (stops timing attacks)
    if not expected or not secrets.compare_digest(password, expected):
        raise HTTPException(401, "Wrong username or password")
    expires = datetime.now(timezone.utc) + timedelta(minutes=TOKEN_MINUTES)
    return jwt.encode({"sub": username, "role": role, "exp": expires}, config.JWT_SECRET, algorithm="HS256")


# Reject missing, fake (bad signature) or expired tokens
def current_user(creds: HTTPAuthorizationCredentials = Depends(bearer)) -> dict:
    try:
        return jwt.decode(creds.credentials, config.JWT_SECRET, algorithms=["HS256"])
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Invalid or expired token")


# Only admins get past this; everyone else gets 403 Forbidden
def require_admin(user: dict = Depends(current_user)) -> dict:
    if user["role"] != "admin":
        raise HTTPException(403, "Admins only")
    return user


# Count each user's requests per minute in Redis; block after CHATS_PER_MINUTE
def rate_limit(user: dict = Depends(current_user)) -> dict:
    key = f"rate:{user['sub']}:{int(time.time() // 60)}"
    try:
        count = _redis.incr(key)
        _redis.expire(key, 60)
    except redis.RedisError:
        return user  # Redis is down: don't block users
    if count > CHATS_PER_MINUTE:
        raise HTTPException(429, "Too many requests, try again in a minute")
    return user
