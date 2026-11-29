from datetime import datetime
from decimal import Decimal
from typing import Literal
from pydantic import AwareDatetime, BaseModel, Field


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
    lead_market: str | None = None
    student_verified: bool = False
    location: dict = Field(default_factory=dict)
    budget_usd: Decimal | None = None
    partial_crm: bool = False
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


class OrderReceipt(BaseModel):
    order_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,128}$")
    lead_id: str
    tier_id: str
    quantity: int = Field(strict=True, ge=1)
    amount_usd: Decimal = Field(ge=0)
    state: Literal["confirmed_mock", "pending_approval"]
    payment_status: Literal["not_charged"]
    quote_id: str | None = None
    hold_id: str | None = None


class TicketHold(BaseModel):
    hold_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,128}$")
    quote_id: str
    tier_id: str
    quantity: int = Field(strict=True, ge=1)
    state: Literal["active"]
    expires_at: AwareDatetime


def matching_order(rows, lead_id, quote_id, hold_id):
    """Recover a lost confirmation only when exactly one identified receipt matches the intent."""
    matches = [row for row in rows if row.get("lead_id") == lead_id and row.get("quote_id") == quote_id
               and row.get("hold_id") == hold_id]
    if matches and matches[0].get("order_id") and all(row == matches[0] for row in matches):
        return matches[0]
    return None
