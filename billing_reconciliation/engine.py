from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from .models import Finding, Invoice, LedgerRow, Payment, Reconciliation, money


def week_bounds(as_of: date) -> tuple[date, date]:
    """Monday–Sunday week that contains the planning date."""
    start = as_of - timedelta(days=as_of.weekday())
    return start, start + timedelta(days=6)


def _index(items, key: str):
    out: dict[str, list] = defaultdict(list)
    for item in items:
        out[getattr(item, key)].append(item)
    return out


def _duplicate_payments(pays: list[Payment]) -> list[str]:
    """Return reasons if payments look duplicated (same id, or same date+amount more than once)."""
    reasons = []
    seen_ids: dict[str, int] = defaultdict(int)
    for pay in pays:
        seen_ids[pay.payment_id] += 1
    for pid, count in seen_ids.items():
        if count > 1:
            reasons.append(f"payment id {pid} appears {count} times")
    buckets: dict[tuple, list[Payment]] = defaultdict(list)
    for pay in pays:
        buckets[(pay.payment_date, pay.amount, pay.method)].append(pay)
    for (day, amount, method), group in buckets.items():
        if len(group) > 1:
            ids = ", ".join(p.payment_id for p in group)
            reasons.append(
                f"{len(group)} payments of {amount} on {day.isoformat()} via {method or 'unknown'} ({ids})"
            )
    return reasons


def reconcile(
    invoices: list[Invoice],
    payments: list[Payment],
    ledger: list[LedgerRow],
    as_of: date,
) -> Reconciliation:
    week_start, week_end = week_bounds(as_of)
    pays_by = _index(payments, "invoice_id")
    ledger_by = _index(ledger, "invoice_id")

    # Payments that do not match any invoice.
    known_ids = {inv.invoice_id for inv in invoices}
    findings: list[Finding] = []
    for pay in payments:
        if pay.invoice_id not in known_ids:
            findings.append(
                Finding(
                    severity="high",
                    code="unmatched_payment",
                    invoice_id=pay.invoice_id,
                    customer="(no invoice)",
                    message=(
                        f"Payment {pay.payment_id} for {pay.amount} on {pay.payment_date.isoformat()} "
                        f"does not match any invoice in the export."
                    ),
                    payment_total=pay.amount,
                )
            )

    clean: list[Invoice] = []
    for inv in invoices:
        pays = pays_by.get(inv.invoice_id, [])
        books = ledger_by.get(inv.invoice_id, [])
        payment_total = money(sum((p.amount for p in pays), Decimal("0.00")))
        ledger_total = money(sum((row.amount for row in books), Decimal("0.00")))
        invoice_findings: list[Finding] = []

        dupes = _duplicate_payments(pays)
        if dupes:
            invoice_findings.append(
                Finding(
                    severity="high",
                    code="duplicate_charge",
                    invoice_id=inv.invoice_id,
                    customer=inv.customer,
                    message=(
                        f"{inv.invoice_id} ({inv.customer}) has duplicate charges: "
                        + "; ".join(dupes)
                        + f". Invoice amount is {inv.amount}; payments total {payment_total}."
                    ),
                    invoice_amount=inv.amount,
                    payment_total=payment_total,
                    ledger_total=ledger_total,
                )
            )

        remaining = inv.amount - payment_total
        if payment_total == 0:
            if inv.due_date < as_of:
                invoice_findings.append(
                    Finding(
                        severity="high",
                        code="overdue",
                        invoice_id=inv.invoice_id,
                        customer=inv.customer,
                        message=(
                            f"{inv.invoice_id} ({inv.customer}) is unpaid and overdue. "
                            f"Amount {inv.amount} was due {inv.due_date.isoformat()}, "
                            f"{(as_of - inv.due_date).days} day(s) ago."
                        ),
                        invoice_amount=inv.amount,
                        payment_total=payment_total,
                        ledger_total=ledger_total,
                    )
                )
            else:
                invoice_findings.append(
                    Finding(
                        severity="medium",
                        code="unpaid",
                        invoice_id=inv.invoice_id,
                        customer=inv.customer,
                        message=(
                            f"{inv.invoice_id} ({inv.customer}) is unpaid. "
                            f"Amount {inv.amount} is due {inv.due_date.isoformat()}."
                        ),
                        invoice_amount=inv.amount,
                        payment_total=payment_total,
                        ledger_total=ledger_total,
                    )
                )
        elif payment_total != inv.amount:
            invoice_findings.append(
                Finding(
                    severity="high",
                    code="amount_mismatch",
                    invoice_id=inv.invoice_id,
                    customer=inv.customer,
                    message=(
                        f"{inv.invoice_id} ({inv.customer}) payment total {payment_total} "
                        f"does not match the invoice amount {inv.amount} "
                        f"(difference {money(payment_total - inv.amount)})."
                    ),
                    invoice_amount=inv.amount,
                    payment_total=payment_total,
                    ledger_total=ledger_total,
                )
            )
            if remaining > 0 and inv.due_date < as_of:
                invoice_findings.append(
                    Finding(
                        severity="medium",
                        code="overdue",
                        invoice_id=inv.invoice_id,
                        customer=inv.customer,
                        message=(
                            f"{inv.invoice_id} ({inv.customer}) still has an open balance of "
                            f"{money(remaining)} after payments, and the due date "
                            f"{inv.due_date.isoformat()} has passed."
                        ),
                        invoice_amount=inv.amount,
                        payment_total=payment_total,
                        ledger_total=ledger_total,
                    )
                )
            elif remaining > 0:
                invoice_findings.append(
                    Finding(
                        severity="medium",
                        code="unpaid",
                        invoice_id=inv.invoice_id,
                        customer=inv.customer,
                        message=(
                            f"{inv.invoice_id} ({inv.customer}) still has an open balance of "
                            f"{money(remaining)} after payments. Due {inv.due_date.isoformat()}."
                        ),
                        invoice_amount=inv.amount,
                        payment_total=payment_total,
                        ledger_total=ledger_total,
                    )
                )

        if not books:
            invoice_findings.append(
                Finding(
                    severity="high",
                    code="unsynced_invoice",
                    invoice_id=inv.invoice_id,
                    customer=inv.customer,
                    message=(
                        f"{inv.invoice_id} ({inv.customer}) for {inv.amount} "
                        f"does not appear in the ledger export."
                    ),
                    invoice_amount=inv.amount,
                    payment_total=payment_total,
                    ledger_total=ledger_total,
                )
            )
        elif ledger_total != inv.amount:
            invoice_findings.append(
                Finding(
                    severity="high",
                    code="amount_mismatch",
                    invoice_id=inv.invoice_id,
                    customer=inv.customer,
                    message=(
                        f"{inv.invoice_id} ({inv.customer}) is posted in the ledger at {ledger_total}, "
                        f"which does not match the invoice amount {inv.amount} "
                        f"(difference {money(ledger_total - inv.amount)})."
                    ),
                    invoice_amount=inv.amount,
                    payment_total=payment_total,
                    ledger_total=ledger_total,
                )
            )

        findings.extend(invoice_findings)
        if not invoice_findings:
            clean.append(inv)

    severity_order = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}
    findings.sort(key=lambda f: (severity_order.get(f.severity, 9), f.code, f.invoice_id))
    return Reconciliation(
        as_of=as_of,
        week_start=week_start,
        week_end=week_end,
        invoices=invoices,
        findings=findings,
        clean=clean,
    )
