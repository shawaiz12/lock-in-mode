import logging
import re
import ssl
import uuid
from datetime import datetime
from typing import Annotated, Any, Literal
from urllib.parse import urlsplit

from pydantic import AwareDatetime, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
from sqlalchemy import URL

logger = logging.getLogger(__name__)

GOOGLE_CLIENT_ID = re.compile(r"[\w-]+\.apps\.googleusercontent\.com")
AD_UNIT = re.compile(r"ca-app-pub-\d{16}/\d{10}")
# RevenueCat's keys say what they are: goog_ / test_ ones are public, sk_ ones are secret.
STORE_PUBLIC_KEY = re.compile(r"(?:goog|test)_\w+")
STORE_SECRET_KEY = re.compile(r"sk_\w+")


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

    # Buying Pro (ADR 0054): Google Play takes the money, RevenueCat tells us about it.
    # Everything here is optional and a wrong value only keeps buying closed: it never
    # stops the server (like GOOGLE_CLIENT_IDS above).
    # PRO_BUYING_OPEN: the switch. Off: the Pro screen says "Coming at launch".
    pro_buying_open: bool = False
    # The app's key (goog_...): public, the app gets it from GET /me/pro.
    revenuecat_public_key: str | None = None
    # The server's key (sk_...): asks RevenueCat what someone has bought.
    revenuecat_secret_key: SecretStr | None = None
    # What RevenueCat puts in the Authorization header when it calls our webhook.
    revenuecat_webhook_auth: SecretStr | None = None
    # Count test purchases (Play's licence testers, RevenueCat's Test Store) as real Pro.
    # On while testing, off at launch.
    revenuecat_sandbox: bool = False
    # Founding members are those who joined the waitlist before this moment (ISO, with a
    # time zone). Empty: everyone on it, until launch day sets it.
    waitlist_founding_until: AwareDatetime | None = None

    # Ads for free accounts (ADR 0062), in the Android app only. ADS_MODE is the switch, and
    # it works at once, without an app update: "off", "test" (Google's own test ads: safe to
    # tap, nobody earns) or "real" (the AdMob units below). Anything else is off.
    ads_mode: Literal["off", "test", "real"] = "off"
    # AdMob's ad units (ca-app-pub-.../...), public by nature. One that's missing or wrong
    # only switches that kind of ad off.
    admob_full_screen_unit: str | None = None
    admob_card_unit: str | None = None
    admob_video_unit: str | None = None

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

    @field_validator("pro_buying_open", "revenuecat_sandbox", mode="before")
    @classmethod
    def _switch(cls, value: object) -> object:
        """On only for a clear yes; anything else is off, never a stopped server."""
        if not isinstance(value, str):
            return value
        return value.strip(" \"'").lower() in {"true", "1", "yes", "on"}

    @field_validator("revenuecat_public_key", mode="before")
    @classmethod
    def _store_public_key(cls, value: object) -> object:
        """This one is sent to every app, so only a public key gets through: a secret key
        pasted here by mistake must not be."""
        return _pick(value, STORE_PUBLIC_KEY, "REVENUECAT_PUBLIC_KEY", "goog_")

    @field_validator("revenuecat_secret_key", mode="before")
    @classmethod
    def _store_secret_key(cls, value: object) -> object:
        return _pick(value, STORE_SECRET_KEY, "REVENUECAT_SECRET_KEY", "sk_")

    @field_validator("revenuecat_webhook_auth", mode="before")
    @classmethod
    def _webhook_auth(cls, value: object) -> object:
        """Trimmed, and long enough that nobody guesses it; otherwise the webhook is off."""
        if not isinstance(value, str) or not value.strip():
            return None
        if len(value.strip()) < 24:
            logger.warning("REVENUECAT_WEBHOOK_AUTH is under 24 characters: the webhook is off")
            return None
        return value.strip()

    @field_validator("ads_mode", mode="before")
    @classmethod
    def _ads_mode(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        mode = value.strip(" \"'\n").lower()
        if mode not in {"", "off", "test", "real"}:
            logger.warning("ADS_MODE is off, test or real: ads are off")
        return mode if mode in {"test", "real"} else "off"

    @field_validator("admob_full_screen_unit", "admob_card_unit", "admob_video_unit", mode="before")
    @classmethod
    def _ad_unit(cls, value: object) -> object:
        """An app id (with ~) is a different thing: asking for an ad with it gets none."""
        if not isinstance(value, str):
            return value
        found = AD_UNIT.fullmatch(value.strip(" \"'\n"))
        if found is None and value.strip():
            logger.warning("An ADMOB_..._UNIT isn't an ad unit (ca-app-pub-.../...): it's off")
        return found.group() if found else None

    @field_validator("waitlist_founding_until", mode="before")
    @classmethod
    def _founding_until(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        try:
            moment = datetime.fromisoformat(value.strip())
        except ValueError:
            moment = None
        if moment is None or moment.tzinfo is None:
            if value.strip():
                logger.warning("WAITLIST_FOUNDING_UNTIL isn't a date with a time zone: ignored")
            return None
        return moment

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
    def buying_ready(self) -> bool:
        """The switch is on AND both keys are there: the app may show "Buy"."""
        return bool(
            self.pro_buying_open and self.revenuecat_public_key and self.revenuecat_secret_key
        )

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


def _pick(value: object, shape: re.Pattern[str], name: str, start: str) -> object:
    """The key inside whatever was pasted (quotes, spaces), or None with a line in the log
    that never repeats the value."""
    if not isinstance(value, str):
        return value
    found = shape.fullmatch(value.strip(" \"'\n"))
    if found is None and value.strip():
        logger.warning("%s isn't a key starting with %s: buying Pro is off", name, start)
    return found.group() if found else None


def _unique_statement_name() -> str:
    return f"__asyncpg_{uuid.uuid4()}__"


settings = Settings()
