from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import RedirectResponse
from authlib.integrations.starlette_client import OAuth
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import get_db
from app.models.user import User
from app.schemas.auth import LoginRequest, RegisterRequest, UserResponse, UserUpdate
from app.services.auth import create_access_token, hash_password, verify_password
from app.api.deps import get_current_user

router = APIRouter(prefix="/api/auth", tags=["auth"])

# ---------------------------------------------------------------------------
# OAuth client setup
# ---------------------------------------------------------------------------
oauth = OAuth()

oauth.register(
    name="google",
    client_id=settings.google_client_id,
    client_secret=settings.google_client_secret,
    server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
    client_kwargs={"scope": "openid email profile"},
)

oauth.register(
    name="github",
    client_id=settings.github_client_id,
    client_secret=settings.github_client_secret,
    authorize_url="https://github.com/login/oauth/authorize",
    access_token_url="https://github.com/login/oauth/access_token",
    api_base_url="https://api.github.com/",
    client_kwargs={"scope": "user:email"},
)

oauth.register(
    name="orcid",
    client_id=settings.orcid_client_id,
    client_secret=settings.orcid_client_secret,
    authorize_url="https://orcid.org/oauth/authorize",
    access_token_url="https://orcid.org/oauth/token",
    api_base_url="https://pub.orcid.org/v3.0/",
    client_kwargs={"scope": "/authenticate"},
)

SUPPORTED_PROVIDERS = {"google", "github", "orcid"}


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@router.post("/register", response_model=UserResponse, status_code=201)
async def register(body: RegisterRequest, db: AsyncSession = Depends(get_db)):
    """Register a new user with email and password."""
    existing = await db.execute(select(User).where(User.email == body.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Email already registered")

    user = User(
        email=body.email,
        display_name=body.display_name,
        password_hash=hash_password(body.password),
        oauth_provider=None,
        oauth_id=None,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


@router.post("/login")
async def email_login(body: LoginRequest, response: Response, db: AsyncSession = Depends(get_db)):
    """Authenticate with email and password."""
    result = await db.execute(select(User).where(User.email == body.email))
    user = result.scalar_one_or_none()
    if not user or not user.password_hash:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    if not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    access_token = create_access_token(str(user.id))
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        samesite="lax",
        secure=not settings.base_url.startswith("http://localhost"),
        max_age=settings.jwt_expiry_days * 24 * 60 * 60,
    )
    return {"status": "ok", "user": UserResponse.model_validate(user)}


@router.get("/login/{provider}")
async def login(provider: str, request: Request):
    """Initiate OAuth redirect for the given provider."""
    if provider not in SUPPORTED_PROVIDERS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported provider: {provider}",
        )
    client = oauth.create_client(provider)
    redirect_uri = f"{settings.base_url}/api/auth/callback/{provider}"
    return await client.authorize_redirect(request, redirect_uri)


@router.get("/callback/{provider}")
async def callback(
    provider: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Handle OAuth callback, find or create user, set JWT cookie, redirect."""
    if provider not in SUPPORTED_PROVIDERS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported provider: {provider}",
        )

    client = oauth.create_client(provider)
    token = await client.authorize_access_token(request)

    # Extract user info depending on provider
    if provider == "google":
        userinfo = token.get("userinfo")
        if not userinfo:
            userinfo = await client.userinfo()
        oauth_id = userinfo["sub"]
        email = userinfo.get("email", "")
        name = userinfo.get("name", email)

    elif provider == "github":
        resp = await client.get("user", token=token)
        profile = resp.json()
        oauth_id = str(profile["id"])
        email = profile.get("email") or ""
        name = profile.get("name") or profile.get("login") or email
        # If email is not public, fetch from /user/emails
        if not email:
            emails_resp = await client.get("user/emails", token=token)
            emails = emails_resp.json()
            primary = next((e for e in emails if e.get("primary")), None)
            if primary:
                email = primary["email"]

    elif provider == "orcid":
        # ORCID returns the ORCID iD in the token response itself
        oauth_id = token.get("orcid")
        name = token.get("name", "")
        email = ""  # ORCID does not return email in basic /authenticate scope

    # Find existing user or create new one
    result = await db.execute(
        select(User).where(User.oauth_provider == provider, User.oauth_id == oauth_id)
    )
    user = result.scalar_one_or_none()

    if not user:
        user = User(
            email=email,
            display_name=name,
            oauth_provider=provider,
            oauth_id=oauth_id,
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)

    # Create JWT and set as httpOnly cookie
    access_token = create_access_token(str(user.id))
    response = RedirectResponse(url=settings.frontend_url, status_code=status.HTTP_302_FOUND)
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        samesite="lax",
        secure=not settings.base_url.startswith("http://localhost"),
        max_age=settings.jwt_expiry_days * 24 * 60 * 60,
    )
    return response


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    """Return the currently authenticated user."""
    return current_user


@router.patch("/me", response_model=UserResponse)
async def update_me(
    update: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update the current user's display_name, zotero_api_key, or zotero_user_id."""
    update_data = update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(current_user, field, value)
    await db.commit()
    await db.refresh(current_user)
    return current_user


@router.post("/logout")
async def logout():
    """Delete the access_token cookie."""
    response = RedirectResponse(url=settings.frontend_url, status_code=status.HTTP_302_FOUND)
    response.delete_cookie(key="access_token")
    return response
