"""RevenueCat's webhook (ADR 0054): "something changed for this person, go and look".

We don't believe what the message says happened. We take only the user ids out of it and ask
RevenueCat ourselves (services/store.py), so repeated, late or forged messages do no harm.
RevenueCat sends a message again (up to 5 times) when we don't answer 200.
"""

import hmac
import logging
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header
from pydantic import BaseModel

from lock_in_mode_api.api.deps import DbSession, Store
from lock_in_mode_api.api.errors import InvalidWebhook, StoreUnavailable
from lock_in_mode_api.core.config import settings
from lock_in_mode_api.core.revenuecat import StoreUnavailableError
from lock_in_mode_api.services import store as store_service

logger = logging.getLogger(__name__)

# Not in the app's API types: only RevenueCat calls it.
router = APIRouter(prefix="/webhooks", tags=["webhooks"], include_in_schema=False)


class StoreEvent(BaseModel):
    type: str
    app_user_id: str | None = None
    original_app_user_id: str | None = None
    aliases: list[str] | None = None
    # TRANSFER: "Restore purchases" on another account moved the subscription.
    transferred_from: list[str] | None = None
    transferred_to: list[str] | None = None

    def people(self) -> set[uuid.UUID]:
        named = [
            self.app_user_id,
            self.original_app_user_id,
            *(self.aliases or []),
            *(self.transferred_from or []),
            *(self.transferred_to or []),
        ]
        return {found for name in named if (found := _uuid(name)) is not None}


class StoreMessage(BaseModel):
    event: StoreEvent


def _uuid(value: str | None) -> uuid.UUID | None:
    try:
        return uuid.UUID(value or "")
    except ValueError:
        return None  # RevenueCat's own anonymous ids ("$RCAnonymousID:...")


def _from_revenuecat(authorization: Annotated[str | None, Header()] = None) -> None:
    expected = settings.revenuecat_webhook_auth
    given = (authorization or "").encode()
    # compare_digest takes the same time however much of it is right.
    if expected is None or not hmac.compare_digest(given, expected.get_secret_value().encode()):
        raise InvalidWebhook


# In `dependencies`, so a stranger is refused before the message is even read (ADR 0008).
@router.post("/revenuecat", dependencies=[Depends(_from_revenuecat)])
async def revenuecat(message: StoreMessage, session: DbSession, store: Store) -> dict[str, int]:
    people = await store_service.known(session, message.event.people())
    if people and store is None:
        raise StoreUnavailable
    for user_id in people:
        assert store is not None
        try:
            await store_service.sync(session, store, user_id)
        except StoreUnavailableError as exc:
            raise StoreUnavailable from exc  # not a 200, so RevenueCat sends it again
    logger.info("RevenueCat %s: %d account(s) checked", message.event.type, len(people))
    return {"checked": len(people)}
