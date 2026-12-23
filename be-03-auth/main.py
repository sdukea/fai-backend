import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Annotated

import httpx
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, EmailStr, Field
from starlette.exceptions import HTTPException as StarletteHTTPException
from supabase import Client, ClientOptions, create_client
from supabase_auth.errors import AuthApiError, AuthError, AuthWeakPasswordError
from supabase_auth.types import User

load_dotenv()

SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_KEY = os.environ["SUPABASE_KEY"]
log = logging.getLogger("uvicorn.error")


def get_supabase() -> Client:
    options = ClientOptions(auto_refresh_token=False, persist_session=False)
    return create_client(SUPABASE_URL, SUPABASE_KEY, options)


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.get(f"{SUPABASE_URL}/auth/v1/health", headers={"apikey": SUPABASE_KEY})
    response.raise_for_status()
    log.info("Server running and connected to Supabase")
    yield


app = FastAPI(title="Auth API", version="1.0", lifespan=lifespan)

SupabaseDep = Annotated[Client, Depends(get_supabase)]


class Credentials(BaseModel):
    email: EmailStr
    password: Annotated[str, Field(min_length=1)]


class Profile(BaseModel):
    id: str
    email: str | None
    created_at: datetime


class Tokens(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str
    expires_in: int


class Error(BaseModel):
    error: str


BAD_INPUT = {400: {"model": Error, "description": "Invalid input"}}
NOT_AUTHORIZED = {401: {"model": Error, "description": "Missing, invalid or expired credentials"}}


@app.exception_handler(StarletteHTTPException)
async def http_error_handler(request: Request, exc: StarletteHTTPException):
    return JSONResponse(status_code=exc.status_code, content={"error": exc.detail}, headers=exc.headers)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    first = exc.errors()[0]
    field = ".".join(str(p) for p in first["loc"] if p != "body") or "body"
    return JSONResponse(status_code=400, content={"error": f"{field}: {first['msg']}"})


@app.exception_handler(AuthError)
async def auth_service_error_handler(request: Request, exc: AuthError):
    if getattr(exc, "status", None) == 429:
        return JSONResponse(status_code=429, content={"error": "Too many attempts, try again later"})
    log.error("Supabase auth error: %s", exc)
    return JSONResponse(status_code=503, content={"error": "Authentication service unavailable"})


def is_rejection(exc: AuthError) -> bool:
    return 400 <= exc.status < 500 and exc.status != 429


def to_profile(user: User) -> Profile:
    return Profile(id=user.id, email=user.email, created_at=user.created_at)


@app.post("/auth/signup", status_code=201, response_model=Profile, responses=BAD_INPUT, summary="Create an account")
def signup(body: Credentials, supabase: SupabaseDep):
    """Register a new user with email and password."""
    try:
        result = supabase.auth.sign_up({"email": body.email, "password": body.password})
    except (AuthApiError, AuthWeakPasswordError) as exc:
        if not is_rejection(exc):
            raise
        raise HTTPException(status_code=400, detail=exc.message)
    return to_profile(result.user)


@app.post("/auth/login", response_model=Tokens, responses={**BAD_INPUT, **NOT_AUTHORIZED}, summary="Log in")
def login(body: Credentials, supabase: SupabaseDep):
    """Exchange email and password for an access token and a refresh token."""
    try:
        session = supabase.auth.sign_in_with_password({"email": body.email, "password": body.password}).session
    except AuthApiError as exc:
        if not is_rejection(exc):
            raise
        raise HTTPException(status_code=401, detail="Invalid login credentials")
    return Tokens(
        access_token=session.access_token,
        refresh_token=session.refresh_token,
        token_type=session.token_type,
        expires_in=session.expires_in,
    )


UNAUTHORIZED = {"WWW-Authenticate": "Bearer"}
bearer = HTTPBearer(auto_error=False, description="Paste the access_token from POST /auth/login")


def access_token(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]) -> str:
    if credentials is None:
        raise HTTPException(status_code=401, detail="Access token required", headers=UNAUTHORIZED)
    return credentials.credentials


Token = Annotated[str, Depends(access_token)]


def current_user(token: Token, supabase: SupabaseDep) -> User:
    try:
        return supabase.auth.get_user(token).user
    except AuthApiError as exc:
        if not is_rejection(exc):
            raise
        raise HTTPException(status_code=401, detail="Invalid or expired token", headers=UNAUTHORIZED)


CurrentUser = Annotated[User, Depends(current_user)]


@app.get("/public/info", summary="Public information")
def public_info():
    """Anyone can read this, no token needed."""
    return {"message": "Welcome stranger! This info is public."}


@app.get("/protected/profile", response_model=Profile, responses=NOT_AUTHORIZED, summary="Your profile")
def profile(user: CurrentUser):
    """Return the logged-in user's id, email and sign-up time."""
    return to_profile(user)


@app.get("/protected/dashboard", responses=NOT_AUTHORIZED, summary="Your dashboard")
def dashboard(user: CurrentUser):
    """A second protected route, guarded by the same dependency."""
    return {"message": f"Welcome back, {user.email}", "user_id": user.id}


@app.post(
    "/auth/logout",
    status_code=204,
    dependencies=[Depends(current_user)],
    responses=NOT_AUTHORIZED,
    summary="Log out",
)
def logout(token: Token, supabase: SupabaseDep):
    """End this session on Supabase."""
    supabase.auth.admin.sign_out(token, "local")
