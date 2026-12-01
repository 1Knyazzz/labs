import os
from datetime import datetime, timedelta, timezone
from itertools import count
from secrets import token_hex
from uuid import uuid4

import httpx
import jwt
from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from pydantic import BaseModel, EmailStr, Field

from app.observability import register

app = FastAPI(title="User Service")
register(app)
users = {}
accounts = {}
refresh_sessions = {}
ids = count(1)
password_hash = PasswordHash.recommended()
secret = os.getenv("JWT_SECRET") or token_hex(32)
bearer = HTTPBearer(auto_error=False)
admin_email = os.getenv("ADMIN_EMAIL")
admin_password = os.getenv("ADMIN_PASSWORD")
if admin_email and admin_password:
    accounts[admin_email] = password_hash.hash(admin_password)


class UserInput(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    age: int | None = Field(default=None, ge=0, le=130)


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class RefreshInput(BaseModel):
    refresh_token: str


def invalid_token():
    return HTTPException(
        401, "Valid token required", headers={"WWW-Authenticate": "Bearer"}
    )


def decode_token(value, expected_kind):
    try:
        payload = jwt.decode(
            value,
            secret,
            algorithms=["HS256"],
            options={"require": ["sub", "exp", "jti", "kind"]},
        )
        if payload["kind"] == expected_kind:
            return payload
    except jwt.InvalidTokenError:
        pass
    raise invalid_token()


def issue_tokens(email):
    now = datetime.now(timezone.utc)
    pair = {}
    for kind, lifetime in (
        ("access", timedelta(minutes=15)),
        ("refresh", timedelta(days=1)),
    ):
        token_id = uuid4().hex
        expires = now + lifetime
        pair[f"{kind}_token"] = jwt.encode(
            {
                "sub": email,
                "exp": expires,
                "jti": token_id,
                "kind": kind,
            },
            secret,
        )
        if kind == "refresh":
            for expired in [
                key
                for key, (_, deadline) in refresh_sessions.items()
                if deadline <= now
            ]:
                del refresh_sessions[expired]
            refresh_sessions[token_id] = (email, expires)
    return {**pair, "token_type": "bearer"}


def consume_refresh(value):
    claims = decode_token(value, "refresh")
    session = refresh_sessions.pop(claims["jti"], None)
    if not session or session[0] != claims["sub"]:
        raise invalid_token()
    return claims["sub"]


def authenticated(token: HTTPAuthorizationCredentials | None = Depends(bearer)):
    if not token:
        raise invalid_token()
    return decode_token(token.credentials, "access")["sub"]


def get_record(user_id):
    if user_id not in users:
        raise HTTPException(404, "User not found")
    return users[user_id]


def check_email(email, exclude_id=None):
    if any(row["email"] == email and key != exclude_id for key, row in users.items()):
        raise HTTPException(409, "Email already registered")


@app.get("/")
async def root():
    return {"message": "User Service is running!", "docs": "/docs"}


@app.get("/health")
async def health():
    return {"status": "healthy"}


@app.post("/signup", status_code=201)
async def signup(data: Credentials):
    if data.email in accounts or data.email == admin_email:
        raise HTTPException(409, "Account already exists")
    accounts[data.email] = password_hash.hash(data.password)
    return {"email": data.email}


@app.post("/login")
async def login(data: Credentials):
    digest = accounts.get(data.email)
    if not digest or not password_hash.verify(data.password, digest):
        raise HTTPException(401, "Invalid credentials")
    return issue_tokens(data.email)


@app.get("/public-info")
async def public_info():
    return {"service": "User Service"}


@app.get("/protected")
async def protected(email: str = Depends(authenticated)):
    return {"email": email}


@app.get("/admin")
async def admin(email: str = Depends(authenticated)):
    if email != admin_email:
        raise HTTPException(403, "Administrator role required")
    return {"role": "admin"}


@app.post("/refresh")
async def refresh(data: RefreshInput):
    return issue_tokens(consume_refresh(data.refresh_token))


@app.post("/logout", status_code=204)
async def logout(data: RefreshInput):
    consume_refresh(data.refresh_token)
    return Response(status_code=204)


@app.post("/token/revoke-all", status_code=204)
async def revoke_all(email: str = Depends(authenticated)):
    for key in [key for key, (owner, _) in refresh_sessions.items() if owner == email]:
        del refresh_sessions[key]
    return Response(status_code=204)


@app.post("/users/", status_code=201)
async def create_user(data: UserInput):
    check_email(data.email)
    user_id = next(ids)
    users[user_id] = {
        "id": user_id,
        **data.model_dump(),
        "created_at": datetime.now(timezone.utc),
        "is_active": True,
    }
    return users[user_id]


@app.get("/users/")
async def list_users(skip: int = 0, limit: int = 10, min_age: int | None = None):
    if skip < 0 or not 1 <= limit <= 100:
        raise HTTPException(422, "Invalid pagination")
    rows = [
        row
        for row in users.values()
        if min_age is None or (row["age"] is not None and row["age"] > min_age)
    ]
    return rows[skip : skip + limit]


@app.get("/users/{user_id}")
async def read_user(user_id: int):
    return get_record(user_id)


@app.put("/users/{user_id}")
async def update_user(user_id: int, data: UserInput, _: str = Depends(authenticated)):
    row = get_record(user_id)
    check_email(data.email, user_id)
    row.update(data.model_dump())
    return row


@app.delete("/users/{user_id}", status_code=204)
async def delete_user(user_id: int, _: str = Depends(authenticated)):
    get_record(user_id)
    del users[user_id]
    return Response(status_code=204)


async def external_request(method, url, **kwargs):
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.request(method, url, **kwargs)
            response.raise_for_status()
            return response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(502, "Upstream service unavailable") from exc


@app.get("/users/{user_id}/posts")
async def posts(user_id: int):
    get_record(user_id)
    return await external_request(
        "GET", "https://jsonplaceholder.typicode.com/posts", params={"userId": user_id}
    )


@app.post("/users/{user_id}/notify")
async def notify(user_id: int, _: str = Depends(authenticated)):
    row = get_record(user_id)
    url = os.getenv("NOTIFICATION_URL")
    if not url:
        raise HTTPException(503, "Notification service is not configured")
    return await external_request(
        "POST",
        url,
        json={
            "user_id": user_id,
            "email": row["email"],
            "message": "Welcome!",
        },
    )
