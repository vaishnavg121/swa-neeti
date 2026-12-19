"""Bring your own NVIDIA key: check it, keep it encrypted, and use it for its owner's work only.

The plain key exists in memory while it is being saved and while one analysis or answer runs.
It is never put in an answer, a case, an event or an error message.
"""
from __future__ import annotations

import json
import logging
import re
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken

from app.agent.routing.adapters import NvidiaProvider
from app.agent.routing.models import FailureType, ModelRole, RoleModelPolicy
from app.agent.routing.provider import ProviderException
from app.agent.routing.router import ModelRouter
from app.core.config import Settings
from app.domain.models import ModelUse
from app.domain.execution import run_database
from app.domain.provider_keys import ProviderKeyRepository
from app.providers.base import LLMProvider
from app.providers.factory import build_profiles
from app.providers.routed import RoleRoutedProvider

logger = logging.getLogger("app.services.provider_keys")

OWN_KEY_PROFILE = "nemotron_3_5_super_vl"
# Change this whenever the wording of the checkbox in Settings changes.
CONSENT_VERSION = "2026-12-19"
# One step may spend this long on the person's key, so that the default model still has time after it.
OWN_KEY_STEP_SECONDS = 90.0
ANALYSIS_WARNING = "Your NVIDIA key did not work for part of this analysis; the default model was used."
ANSWER_WARNING = "Your NVIDIA key did not work for this answer; the default model was used."

_KEY_FORMAT = re.compile(r"nvapi-[A-Za-z0-9_-]{20,200}")


class ProviderKeyError(RuntimeError):
    """The key was not saved. The message can be shown as is and never contains the key."""

    def __init__(self, message: str, code: str, status: int = 422):
        super().__init__(message)
        self.code = code
        self.status = status


@lru_cache(maxsize=2)
def _cipher(secret: str) -> Fernet | None:
    try:
        return Fernet(secret)
    except ValueError:
        logger.error("[KEY_ENCRYPTION_SECRET_INVALID] saving NVIDIA keys stays off; the setting must be a Fernet key")
        return None


def cipher_from(settings: Settings) -> Fernet | None:
    """None while the feature is off."""
    secret = settings.swaneeti_key_encryption_secret
    return _cipher(secret.get_secret_value()) if secret else None


async def check_with_nvidia(key: str, settings: Settings, transport=None) -> None:
    """One request for a single token, which proves both the key and its access to the model."""
    profile = build_profiles()[OWN_KEY_PROFILE].model_copy(update={"max_output_tokens": 1, "timeout_read": 30.0})
    provider = NvidiaProvider(api_key=key, base_url=settings.nvidia_base_url, transport=transport)
    try:
        await provider._post(profile, provider._payload(profile, [{"role": "user", "content": "Hi"}], json_mode=False))
    except ProviderException as exc:
        if exc.failure_type == FailureType.AUTHENTICATION:
            raise ProviderKeyError("NVIDIA did not accept this key. Check that you copied all of it and that it is still active.", "KEY_REFUSED") from None
        if exc.failure_type == FailureType.MODEL_UNAVAILABLE:
            raise ProviderKeyError("This key cannot use the model that Swa.Neeti needs, so it was not saved.", "MODEL_UNAVAILABLE") from None
        if exc.failure_type == FailureType.RATE_LIMIT:
            raise ProviderKeyError("NVIDIA is limiting requests for this key right now, so it could not be checked. Try again in a minute.", "KEY_NOT_CHECKED", 503) from None
        raise ProviderKeyError("NVIDIA could not be reached to check this key, so it was not saved. Try again in a moment.", "KEY_NOT_CHECKED", 503) from None


class OwnKeyProvider(LLMProvider):
    """Runs every step on the person's key, and any step that fails there on the default provider.

    Made for one analysis or answer and then dropped, so the key and its failures are never shared.
    """

    def __init__(self, own: LLMProvider | None, default: LLMProvider):
        self._own = own
        self._default = default
        self.fell_back = own is None
        self._answered = False

    @property
    def own_key_worked(self) -> bool:
        return self._answered or not self.fell_back

    async def structured(self, **request):
        if self._own is not None:
            try:
                result = await self._own.structured(**request)
                self._answered = True
                return result
            except ProviderException as exc:
                self.fell_back = True
                logger.warning("[OWN_KEY_FALLBACK] failure_type=%s", exc.failure_type.value)
                if exc.failure_type in (FailureType.AUTHENTICATION, FailureType.QUOTA_EXHAUSTED):
                    self._own = None  # the next steps would be refused in the same way
        return await self._default.structured(**request)


def model_use(provider: LLMProvider) -> ModelUse:
    """What to tell the person about the model that did the work."""
    if not isinstance(provider, OwnKeyProvider):
        return ModelUse(source="free_model")
    return ModelUse(source="own_nvidia_key" if provider.own_key_worked else "free_model", fell_back=provider.fell_back)


def build_own_key_provider(key: str, settings: Settings, transport=None) -> RoleRoutedProvider:
    return RoleRoutedProvider(router=ModelRouter(
        providers={"nvidia": NvidiaProvider(api_key=key, base_url=settings.nvidia_base_url, transport=transport)},
        profiles={OWN_KEY_PROFILE: build_profiles()[OWN_KEY_PROFILE]},
        policies={role: RoleModelPolicy(role=role, primary_profile_id=OWN_KEY_PROFILE) for role in ModelRole},
        role_deadline_seconds=min(settings.role_deadline_seconds, OWN_KEY_STEP_SECONDS),
    ))


class ProviderKeyService:
    def __init__(self, repository: ProviderKeyRepository, settings: Settings):
        self.repository = repository
        self.settings = settings
        self.cipher = cipher_from(settings)

    @property
    def enabled(self) -> bool:
        return self.cipher is not None

    async def _io(self, fn, *args):
        return await run_database(self.repository.conn, fn, *args)

    async def describe(self) -> dict | None:
        return await self._io(self.repository.describe)

    async def save(self, api_key: str, consent: bool) -> dict:
        if consent is not True:
            raise ProviderKeyError("Tick the box to confirm that you understand how your key and case text are used.", "CONSENT_REQUIRED")
        key = api_key.strip()
        if not _KEY_FORMAT.fullmatch(key):
            raise ProviderKeyError("This does not look like an NVIDIA key. It starts with nvapi- and has no spaces.", "KEY_FORMAT")
        await check_with_nvidia(key, self.settings)
        # The owner's id is sealed in with the key, so a row copied to another account is useless.
        sealed = self.cipher.encrypt(json.dumps({"user": self.repository.user_id, "key": key}).encode()).decode()
        await self._io(self.repository.save, sealed, key[-4:], CONSENT_VERSION)
        return await self.describe()

    async def delete(self) -> None:
        await self._io(self.repository.delete)

    def _open(self, ciphertext: str) -> str | None:
        try:
            sealed = json.loads(self.cipher.decrypt(ciphertext.encode()))
        except InvalidToken:
            sealed = {}
        if sealed.get("user") == self.repository.user_id:
            return sealed["key"]
        logger.error("[OWN_KEY_UNREADABLE] a stored key cannot be opened; was SWANEETI_KEY_ENCRYPTION_SECRET changed?")
        return None

    async def provider_for_run(self, default: LLMProvider) -> LLMProvider:
        """The default provider itself, unless this person has saved a key."""
        ciphertext = await self._io(self.repository.ciphertext) if self.enabled else None
        if not ciphertext:
            return default
        key = self._open(ciphertext)
        return OwnKeyProvider(build_own_key_provider(key, self.settings) if key else None, default)
