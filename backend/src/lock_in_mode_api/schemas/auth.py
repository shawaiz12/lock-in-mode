from typing import Literal

from pydantic import BaseModel, Field


class TokenPair(BaseModel):
    """What every successful sign-in or refresh returns."""

    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = Field(description="Access token lifetime in seconds.")
    deletion_cancelled: bool = Field(
        default=False,
        description=(
            "True when this Google/Apple sign-in cancelled the account's deletion "
            '(ADR 0024): show "Welcome back, your account won\'t be deleted".'
        ),
    )


class SignInProvidersRead(BaseModel):
    """Which sign-ins this server accepts (ADR 0051), so the app only shows buttons that
    work. The ids are public: they name our app to Google, they don't open anything."""

    google_client_id: str | None = Field(
        description="The web client id the app asks Google with; null: Google sign-in is off."
    )


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=1, max_length=200)


class IdTokenRequest(BaseModel):
    """Google sign-in: just the ID token the app got from Google."""

    # Real ID tokens are ~1-2 KB; the cap stops someone posting megabytes at us.
    id_token: str = Field(min_length=1, max_length=4096)


class GoogleDeletionRequest(IdTokenRequest):
    """The website's "delete my account" (ADR 0052)."""

    nonce: str = Field(
        min_length=1,
        max_length=200,
        description="The raw nonce. The page sent its SHA-256 hex digest to Google.",
    )


class AppleIdTokenRequest(IdTokenRequest):
    nonce: str = Field(
        min_length=1,
        max_length=200,
        description="The raw nonce. The app sent its SHA-256 hex digest to Apple.",
    )
