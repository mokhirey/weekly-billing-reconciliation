from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal


def money(value: str | Decimal) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"))


@dataclass(frozen=True)
class Invoice:
    invoice_id: str
    customer: str
    issue_date: date
    due_date: date
    amount: Decimal
    currency: str = "USD"
    memo: str = ""


@dataclass(frozen=True)
class Payment:
    payment_id: str
    invoice_id: str
    payment_date: date
    amount: Decimal
    method: str = ""


@dataclass(frozen=True)
class LedgerRow:
    ledger_id: str
    invoice_id: str
    posted_date: date
    amount: Decimal
    account: str = ""


@dataclass
class Finding:
    severity: str
    code: str
    invoice_id: str
    customer: str
    message: str
    invoice_amount: Decimal = Decimal("0.00")
    payment_total: Decimal = Decimal("0.00")
    ledger_total: Decimal = Decimal("0.00")


@dataclass
class Reconciliation:
    as_of: date
    week_start: date
    week_end: date
    invoices: list[Invoice]
    findings: list[Finding] = field(default_factory=list)
    clean: list[Invoice] = field(default_factory=list)
