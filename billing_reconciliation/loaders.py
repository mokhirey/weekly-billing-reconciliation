from __future__ import annotations

import csv
from datetime import date, datetime
from pathlib import Path

from .models import Invoice, LedgerRow, Payment, money


def _parse_date(value: str) -> date:
    return datetime.strptime(value.strip()[:10], "%Y-%m-%d").date()


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return [
            {k: (v or "").strip() for k, v in row.items()}
            for row in csv.DictReader(handle)
            if any((v or "").strip() for v in row.values())
        ]


def load_invoices(path: Path) -> list[Invoice]:
    invoices = []
    for row in _rows(path):
        invoices.append(
            Invoice(
                invoice_id=row["invoice_id"],
                customer=row["customer"],
                issue_date=_parse_date(row["issue_date"]),
                due_date=_parse_date(row["due_date"]),
                amount=money(row["amount"]),
                currency=row.get("currency") or "USD",
                memo=row.get("memo") or "",
            )
        )
    return invoices


def load_payments(path: Path) -> list[Payment]:
    payments = []
    for row in _rows(path):
        payments.append(
            Payment(
                payment_id=row["payment_id"],
                invoice_id=row["invoice_id"],
                payment_date=_parse_date(row["payment_date"]),
                amount=money(row["amount"]),
                method=row.get("method") or "",
            )
        )
    return payments


def load_ledger(path: Path) -> list[LedgerRow]:
    entries = []
    for row in _rows(path):
        entries.append(
            LedgerRow(
                ledger_id=row["ledger_id"],
                invoice_id=row["invoice_id"],
                posted_date=_parse_date(row["posted_date"]),
                amount=money(row["amount"]),
                account=row.get("account") or "",
            )
        )
    return entries
