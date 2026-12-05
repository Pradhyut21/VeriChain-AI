from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Verdict = Literal["APPROVE", "REVIEW", "BLOCK"]
Kind = Literal["purchase_order", "quotation", "invoice", "approval", "policy", "note"]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Amount = Annotated[int, Field(strict=True, ge=1, le=1_000_000_000_000)]
Currency = Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DecisionRequest(Contract):
    request_reference: ShortText
    vendor: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
    amount_minor: Amount
    currency: Currency = "USD"
    document_ids: list[UUID] = Field(max_length=16)
    as_of: date | None = None
    synthetic: bool = False

    @model_validator(mode="after")
    def check_scope(self):
        if len(self.document_ids) != len(set(self.document_ids)):
            raise ValueError("Document IDs must be unique")
        if self.as_of is not None and not self.synthetic:
            raise ValueError("Custom decision dates are reserved for synthetic evaluation")
        return self


class Source(Contract):
    document_id: str
    filename: str
    locator: str
    excerpt: str
    document_sha256: str
    ingested_at: str


class Evidence(Contract):
    id: str
    document_id: str
    kind: Kind
    issued_on: date | None = None
    reference: str | None = None
    excerpt: str = Field(min_length=1, max_length=3900)
    vendor: str | None = None
    amount_minor: Amount | None = None
    currency: str | None = None
    approval_role: str | None = None
    approval_granted: bool | None = None
    policy_version: str | None = None


class CoreRequest(Contract):
    decision_id: str
    request_reference: str
    vendor: str
    amount_minor: Amount
    currency: Currency
    as_of: date
    synthetic: bool
    evidence: list[Evidence] = Field(max_length=64)
    contradiction_ids: list[str] = Field(max_length=128)
    suspicious_document_ids: list[str] = Field(max_length=32)
    verifier_unavailable: bool


class Finding(Contract):
    code: str
    disposition: Verdict
    message: str
    evidence_ids: list[str]


class CoreReceipt(Contract):
    id: str
    decision: Verdict
    policy_version: str
    policy_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    findings: list[Finding]
    ledger_sequence: int = Field(ge=1)
    ledger_hash: str = Field(pattern=r"^[a-f0-9]{64}$")


class Outcome(Contract):
    observed_decision: Verdict
    reviewer: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
    verification_reference: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)
    ]
    verified: Literal[True]
