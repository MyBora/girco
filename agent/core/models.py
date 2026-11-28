from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, Field


class Permissions(BaseModel):
    voice: bool
    whatsapp: bool
    email: bool
    opted_out_all: bool


class Lead(BaseModel):
    id: str
    name: str
    segment: str
    permissions: Permissions
    deal_stage: str
    preferred_language: str
    interested_tier: str
    location: dict = Field(default_factory=dict)
    budget_usd: Decimal
    intent_score: float = 0
    details: dict | None = None
    notes: str | None = None
    next_action: str | None = None
    key_objection: str | None = None
    version: int | str = 1


class Quote(BaseModel):
    quote_id: str
    lead_id: str
    tier_id: str
    final_price_usd: Decimal = Field(ge=0)
    quantity: int = Field(ge=1, le=10)
    expires_at: datetime
    business_version: int
    campaign_code: str | None = None

    def valid(self, now, version):
        return self.expires_at > now and self.business_version == version
