"""Tek admin girişi + JWT. (Sahibi: Modül 3)

Kullanıcı adı/şifre veritabanında değil ortam değişkenindedir (ADMIN_USERNAME / ADMIN_PASSWORD):
tek kullanıcı olduğu için tablo + hash gereksiz karmaşıklık olurdu (bkz. ADR-0010).
"""
import hmac
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

router = APIRouter(prefix="/api/auth", tags=["auth"])
bearer = HTTPBearer(auto_error=False)
ALGO = "HS256"


class LoginIn(BaseModel):
    username: str
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str


def create_token(settings, username: str) -> str:
    exp = datetime.now(UTC) + timedelta(hours=settings.jwt_hours)
    return jwt.encode({"sub": username, "exp": exp}, settings.jwt_secret, algorithm=ALGO)


def decode_token(settings, token: str) -> str:
    """Geçerliyse kullanıcı adını döndürür, değilse HTTP 401."""
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=[ALGO])["sub"]
    except jwt.PyJWTError as e:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Oturum geçersiz veya süresi dolmuş") from e


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, request: Request) -> TokenOut:
    s = request.app.state.settings
    # compare_digest: zamanlama saldırısına karşı sabit süreli karşılaştırma
    ok = hmac.compare_digest(body.username, s.admin_username) & hmac.compare_digest(
        body.password.encode(), s.admin_password.encode())
    if not ok:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Kullanıcı adı veya şifre hatalı")
    return TokenOut(access_token=create_token(s, body.username), username=body.username)


def require_admin(request: Request,
                  cred: HTTPAuthorizationCredentials | None = Depends(bearer)) -> str:
    if cred is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Giriş yapılmamış")
    return decode_token(request.app.state.settings, cred.credentials)
