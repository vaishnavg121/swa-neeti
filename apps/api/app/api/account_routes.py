from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator

from app.api.routes import get_account, get_case_service, get_document_storage, get_evidence_repository, get_provider_keys, get_usage
from app.core.auth import User, current_user
from app.core.config import get_settings
from app.domain.accounts import AccountRepository
from app.domain.execution import run_database
from app.services.cases_v2 import CaseApplicationService
from app.services.provider_keys import ProviderKeyService
from app.services.supabase import delete_sign_in
from app.services.usage import UsageLimiter

router = APIRouter(prefix="/api", tags=["account"])


class SignInOptions(BaseModel):
    """Decided by the server, so the sign-in page never offers something that cannot work."""

    required: bool
    google: bool
    phone: bool
    invite_only: bool
    max_upload_mb: int


class UsageLine(BaseModel):
    kind: str
    used: int
    limit: int


class AccountResponse(BaseModel):
    id: str
    display_name: str | None
    email: str | None
    phone: str | None
    avatar_url: str | None
    providers: list[str]
    created_at: str
    case_count: int
    usage: list[UsageLine]


class UpdateAccountRequest(BaseModel):
    display_name: str = Field(min_length=1, max_length=80)

    @field_validator("display_name")
    @classmethod
    def tidy(cls, value: str) -> str:
        tidy = " ".join(value.split())
        if not tidy:
            raise ValueError("Enter a name.")
        return tidy


@router.get("/sign-in-options", response_model=SignInOptions)
async def sign_in_options() -> SignInOptions:
    settings = get_settings()
    required = bool(settings.supabase_url)
    return SignInOptions(required=required, google=required, phone=required and settings.swaneeti_phone_sign_in,
                         invite_only=bool(settings.swaneeti_allowed_emails.strip()), max_upload_mb=settings.max_upload_mb)


def _response(user: User, account: AccountRepository, usage: UsageLimiter) -> AccountResponse:
    profile = account.profile()
    return AccountResponse(id=user.id, display_name=profile["display_name"] or user.name, email=user.email, phone=user.phone, avatar_url=user.avatar_url,
                           providers=list(user.providers), created_at=str(profile["created_at"]), case_count=account.case_count(), usage=usage.summary())


@router.get("/account", response_model=AccountResponse)
async def read_account(user: User = Depends(current_user), account: AccountRepository = Depends(get_account), usage: UsageLimiter = Depends(get_usage)) -> AccountResponse:
    return await run_database(account.conn, _response, user, account, usage)


@router.patch("/account", response_model=AccountResponse)
async def update_account(payload: UpdateAccountRequest, user: User = Depends(current_user), account: AccountRepository = Depends(get_account), usage: UsageLimiter = Depends(get_usage)) -> AccountResponse:
    def update() -> AccountResponse:
        account.set_display_name(payload.display_name)
        return _response(user, account, usage)

    return await run_database(account.conn, update)


@router.delete("/account", status_code=204)
async def delete_account(user: User = Depends(current_user), account: AccountRepository = Depends(get_account), service: CaseApplicationService = Depends(get_case_service),
                         evidence=Depends(get_evidence_repository), storage=Depends(get_document_storage),
                         provider_keys: ProviderKeyService = Depends(get_provider_keys)) -> None:
    """Delete every case, document and setting of this person, then the sign-in itself.

    Each step can be repeated, so a request that stops half-way is finished by sending it again.
    """
    await provider_keys.delete()
    cases = await service._io(service.repository.list_cases)
    for item in cases:
        case_id = UUID(item["case_id"])
        documents = await run_database(evidence, evidence.list_documents, case_id)
        await storage.delete(user.id, case_id, [document.document_id for document in documents])
        await service.delete(case_id)
    if user.is_local:
        return
    await delete_sign_in(get_settings(), user.id)
    await run_database(account.maintenance, account.delete_everything)
