import logging
import re
import ssl
import uuid
from typing import Annotated, Any, Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
from sqlalchemy import URL

logger = logging.getLogger(__name__)

GOOGLE_CLIENT_ID = re.compile(r"[\w-]+\.apps\.googleusercontent\.com")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        extra="ignore",
        # Never echo raw values in validation errors: they can contain secrets.
        hide_input_in_errors=True,
    )

    postgres_user: str
    postgres_password: str
    postgres_db: str
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    # Encryption to Postgres (ADR 0028). "prefer" (asyncpg's own default) suits local
    # Docker, which has no TLS. Hosted Postgres (Supabase) needs "verify-full": encrypted
    # AND the server's certificate checked, so nobody in the middle can pretend to be it.
    postgres_sslmode: Literal["disable", "prefer", "require", "verify-full"] = "prefer"
    # The certificate authority to trust instead of the system's (ADR 0030), as PEM text:
    # "-----BEGIN CERTIFICATE----- ...". Supabase signs its database certificates with
    # its own CA ("Supabase Root 2021 CA"), which no system trusts, so verify-full needs
    # it. Empty: trust the system's certificates (most other hosts). A value pasted
    # on one line with literal \n between lines works too.
    postgres_ssl_root_cert: str | None = None
    # Connecting through a transaction pooler (ADR 0031): Supabase's port 6543, used by
    # the API on Vercel. The pooler lends us a real database connection for ONE
    # transaction, then gives it to someone else. Two consequences:
    # - prepared statements (asyncpg caches them per connection) don't survive the swap,
    #   so they're switched off;
    # - the pooler already pools, so the app opens a fresh connection per request instead
    #   of keeping its own pool (connections parked in a frozen serverless instance would
    #   only go stale). See core/db.py.
    # Migrations, the seed, backups and the cleanup job use the session pooler (5432).
    postgres_transaction_pooler: bool = False

    # Which commit this server runs (ADR 0028, 0031). The deploy job passes the commit id
    # (vercel deploy --env, or a Docker build argument); /health/live reports it, so CI
    # can see the new version is live.
    app_version: str = "dev"

    # Auth (ADR 0005). No default: the app refuses to start without a real secret.
    jwt_secret: SecretStr
    access_token_ttl_minutes: int = 15
    refresh_token_ttl_days: int = 60
    # Guests (ADR 0027): their refresh token is their only way back in, so it lasts a
    # year from the last time the app used it. Google/Apple accounts can sign in again.
    guest_refresh_token_ttl_days: int = 365

    # Sign in with Google / Apple (ADR 0005). Empty means that provider is switched off,
    # so the API runs fine before the mobile app exists.
    # GOOGLE_CLIENT_IDS: the client ids a token may be made for. The WEB client's id comes
    # first: the app asks Google with it (GET /auth/providers, ADR 0051), and Google then
    # makes tokens for that id on Android too. NoDecode: read by `_client_ids` below, not as
    # strict JSON. On 2026-12-22 the site went down right after this setting was added.
    google_client_ids: Annotated[list[str], NoDecode] = []
    apple_bundle_id: str | None = None

    # Redis (rate limiting now; caching and Celery later). A URL, because hosted Redis
    # (e.g. Upstash) hands you one: rediss://default:<password>@<host>:6379
    # rediss = TLS. Plain redis:// only for this machine or a compose service (ADR 0031).
    redis_url: str = "redis://localhost:6379/0"

    # Rate limits (ADR 0008): max requests per client IP per minute, per sign-in endpoint.
    # Generous on purpose: mobile carriers put many phones behind one shared IP.
    auth_rate_limit_per_minute: int = 20

    # Behind a hosting proxy (ADR 0028), the connection comes from the proxy, and the real
    # caller is in the X-Forwarded-For header. 0 = no proxy: use the connection's address
    # (local). 1 = one proxy in front: trust only the LAST entry, the one our own proxy
    # added. Entries before it come from the caller and can be made up.
    trusted_proxy_hops: int = Field(default=0, ge=0, le=5)

    # Deleting accounts (ADR 0024): how often the API erases accounts whose 30 days are
    # over. 0 switches the background task off (sign-in still erases a due account).
    account_cleanup_interval_seconds: int = 3600

    # "Download my data" (ADR 0027): exports per account per hour.
    export_rate_limit_per_hour: int = 3

    # The buddy on Home (ADR 0038): False switches the character off for everyone without an
    # app update (GET /me/buddy says so and Home shows the plain world card).
    buddy_enabled: bool = True

    # Shown on the privacy and "delete my account" pages (ADR 0052): public.
    contact_email: str = "modelockin18@gmail.com"

    # The waitlist page (ADR 0037). Everything the page promises comes from here, so a
    # change of plan is one setting, not a hunt through the HTML.
    # The founding-member offer: this % off the first year of Pro for everyone who joins
    # before launch. 0 hides the offer.
    waitlist_founding_discount_percent: int = Field(default=50, ge=0, le=100)
    # The top N of the line get the app before everyone else (early access).
    waitlist_top_spots: int = Field(default=20, ge=1, le=1000)
    # The page shows "N people locked in" only from this many (a real count, never padded;
    # a tiny number reads as "nobody's here").
    waitlist_count_shown_from: int = Field(default=100, ge=0)
    # Shown on the page as "Launching <this>": when the app comes out. Words, so a month
    # ("January 2027") works too once the date is firm (ADR 0040: "soon" until then).
    waitlist_launch_label: str = "soon"
    # New signups per IP address per hour (on top of the per-minute limit): people
    # behind one mobile carrier share an IP, so it's generous; scripts making fake
    # friends to climb the line hit it fast.
    waitlist_joins_per_ip_per_hour: int = Field(default=30, ge=1)

    # Lock In Pro (ADR 0041). What the Pro screen shows, in US dollars; at launch the store
    # shows each person's own price (Pakistan ~PKR 299 / PKR 1,999). The free trial comes
    # with the yearly plan only. The founding offer reuses waitlist_founding_discount_percent.
    pro_monthly_price_usd: float = Field(default=4.99, gt=0)
    pro_yearly_price_usd: float = Field(default=29.99, gt=0)
    pro_trial_days: int = Field(default=14, ge=0, le=31)

    # Move to another phone (ADR 0042): how long a move code works, and how many codes
    # one account may make per hour (each new one replaces the last).
    move_code_ttl_seconds: int = Field(default=600, ge=60, le=3600)
    move_codes_per_hour: int = Field(default=10, ge=1)

    @field_validator("google_client_ids", mode="before")
    @classmethod
    def _client_ids(cls, value: object) -> object:
        """Pick the ids out of whatever was pasted: a JSON list, one bare id, commas, curly
        quotes. Google sign-in is optional, so a wrong value switches it off and never
        stops the server. Only real client ids get through: the first one is public, and a
        client secret pasted here by mistake must not be."""
        if not isinstance(value, str):
            return value
        ids = GOOGLE_CLIENT_ID.findall(value)
        if value.strip(" []") and not ids:
            logger.warning("GOOGLE_CLIENT_IDS holds no Google client id: Google sign-in is off")
        return ids

    @field_validator("jwt_secret")
    @classmethod
    def jwt_secret_must_be_long(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value()) < 32:
            raise ValueError(
                "JWT_SECRET must be at least 32 characters. Generate one with: "
                'python -c "import secrets; print(secrets.token_urlsafe(48))"'
            )
        return value

    @field_validator("redis_url")
    @classmethod
    def remote_redis_must_use_tls(cls, value: str) -> str:
        # Found going live (ADR 0031): a redis:// URL to Upstash connects, then the server
        # hangs up (it only speaks TLS), and rate limiting quietly switches itself off.
        # A Redis on another machine is one whose host has a dot (a real domain or an IP
        # address): localhost and compose service names ("redis") have none.
        parts = urlsplit(value)
        host = parts.hostname or ""
        local = host in {"localhost", "127.0.0.1", "::1"} or "." not in host
        if parts.scheme == "redis" and not local:
            raise ValueError(
                "REDIS_URL must start with rediss:// (two s's: TLS) for a Redis on another "
                "machine. Copy the rediss:// URL from Upstash, not the redis-cli line."
            )
        if parts.scheme not in {"redis", "rediss"}:
            raise ValueError("REDIS_URL must start with rediss:// (or redis:// locally).")
        return value

    @field_validator("postgres_ssl_root_cert")
    @classmethod
    def root_cert_must_be_a_certificate(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        pem = value.strip().replace("\\n", "\n")
        try:
            ssl.create_default_context(cadata=pem)
        except (ssl.SSLError, ValueError) as error:
            raise ValueError(
                "POSTGRES_SSL_ROOT_CERT must be the PEM text of a CA certificate "
                "(-----BEGIN CERTIFICATE----- ... -----END CERTIFICATE-----)."
            ) from error
        return pem

    @model_validator(mode="after")
    def root_cert_needs_verify_full(self) -> "Settings":
        # Any other mode would never look at the certificate: refuse rather than
        # quietly connect without the check someone thought they had turned on.
        if self.postgres_ssl_root_cert and self.postgres_sslmode != "verify-full":
            raise ValueError("POSTGRES_SSL_ROOT_CERT only works with POSTGRES_SSLMODE=verify-full.")
        return self

    @property
    def database_url(self) -> URL:
        # SQLAlchemy's own cache of prepared statements, on top of asyncpg's: off behind
        # a transaction pooler, like asyncpg's (database_connect_args).
        query = {"prepared_statement_cache_size": "0"} if self.postgres_transaction_pooler else {}
        return URL.create(
            drivername="postgresql+asyncpg",
            username=self.postgres_user,
            password=self.postgres_password,
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
            query=query,
        )

    @property
    def database_connect_args(self) -> dict[str, Any]:
        """Extra asyncpg options, shared by the app's engine and Alembic's."""
        # timeout: give up connecting after 5 s instead of hanging a request.
        ssl_option: str | ssl.SSLContext = self.postgres_sslmode
        if self.postgres_sslmode == "verify-full":
            # Given the plain string, asyncpg looks for ~/.postgresql/root.crt like psql
            # does, which no server image has. Python's default context checks the
            # certificate AND the host name against the system's trusted certificates,
            # the same ones a browser uses: exactly verify-full, nothing to install.
            # With POSTGRES_SSL_ROOT_CERT it trusts ONLY that CA (ADR 0030), still
            # checking the host name.
            ssl_option = ssl.create_default_context(cadata=self.postgres_ssl_root_cert)
        args: dict[str, Any] = {"timeout": 5, "ssl": ssl_option}
        if self.postgres_transaction_pooler:
            # No cached prepared statements, and a never-reused name for the few that
            # SQLAlchemy still prepares, so two clients sharing one database connection
            # can't collide on "__asyncpg_stmt_1__" (SQLAlchemy's documented setup).
            args["statement_cache_size"] = 0
            args["prepared_statement_name_func"] = _unique_statement_name
        return args


def _unique_statement_name() -> str:
    return f"__asyncpg_{uuid.uuid4()}__"


settings = Settings()
