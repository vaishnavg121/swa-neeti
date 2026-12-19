"""A signed-in person's own NVIDIA key. The key goes in and never comes out."""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from pydantic import BaseModel, SecretStr, StrictBool

from app.api.routes import get_provider_keys
from app.services.provider_keys import ProviderKeyError, ProviderKeyService


class PrivateBodyRoute(APIRoute):
    """FastAPI's own validation errors repeat what was sent, which here would be the key."""

    def get_route_handler(self):
        handle = super().get_route_handler()

        async def handler(request):
            try:
                return await handle(request)
            except RequestValidationError:
                raise HTTPException(status_code=422, detail={"error": "INVALID_REQUEST", "message": "Enter your NVIDIA key and tick the box."}) from None

        return handler


router = APIRouter(prefix="/api/me", tags=["account"], route_class=PrivateBodyRoute)


class SaveProviderKeyRequest(BaseModel):
    api_key: SecretStr
    consent: StrictBool = False


class ProviderKeyResponse(BaseModel):
    provider: str
    last4: str
    consented_at: str


async def enabled_keys(keys: ProviderKeyService = Depends(get_provider_keys)) -> ProviderKeyService:
    if not keys.enabled:
        raise HTTPException(status_code=503, detail={"error": "NOT_ENABLED", "message": "Using your own NVIDIA key is not enabled."})
    return keys


@router.get("/provider-key", response_model=ProviderKeyResponse | None)
async def read_provider_key(keys: ProviderKeyService = Depends(enabled_keys)):
    return await keys.describe()


@router.put("/provider-key", response_model=ProviderKeyResponse)
async def save_provider_key(payload: SaveProviderKeyRequest, keys: ProviderKeyService = Depends(enabled_keys)):
    try:
        return await keys.save(payload.api_key.get_secret_value(), payload.consent)
    except ProviderKeyError as exc:
        raise HTTPException(status_code=exc.status, detail={"error": exc.code, "message": str(exc)}) from None


@router.delete("/provider-key", status_code=204)
async def delete_provider_key(keys: ProviderKeyService = Depends(enabled_keys)) -> None:
    await keys.delete()
