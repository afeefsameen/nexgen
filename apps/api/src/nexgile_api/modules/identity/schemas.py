"""Identity module Pydantic schemas."""

from uuid import UUID

from pydantic import BaseModel


class LoginRequest(BaseModel):
    """OIDC code login request (email/subject/issuer come only from OIDC token)."""

    firm_slug: str
    oidc_code: str


class MFAVerifyRequest(BaseModel):
    """Simulated MFA step-up verification request."""

    code: str


class SwitchWorkspaceRequest(BaseModel):
    """Switch active user group workspace."""

    user_group: str


class UserMeResponse(BaseModel):
    """Current authenticated user profile and scopes."""

    user_id: UUID
    firm_id: UUID
    email: str
    full_name: str
    active_user_group: str
    available_user_groups: list[str]
    roles: list[str]
    mfa_verified: bool
