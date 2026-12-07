from __future__ import annotations

import csv
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

from .models import Reconciliation, money


def render_report(result: Reconciliation) -> str:
    by_code: dict[str, list] = defaultdict(list)
    for finding in result.findings:
        by_code[finding.code].append(finding)

    outstanding = money(
        sum(
            (
                f.invoice_amount - f.payment_total
                for f in result.findings
                if f.code in {"unpaid", "overdue"} and f.invoice_amount > f.payment_total
            ),
            Decimal("0.00"),
        )
    )
    # Deduplicate outstanding by invoice (an invoice can have both amount_mismatch and unpaid)
    seen = set()
    outstanding = Decimal("0.00")
    for finding in result.findings:
        if finding.code not in {"unpaid", "overdue"}:
            continue
        if finding.invoice_id in seen:
            continue
        seen.add(finding.invoice_id)
        remaining = finding.invoice_amount - finding.payment_total
        if remaining > 0:
            outstanding += remaining
    outstanding = money(outstanding)

    lines = [
        "# Weekly billing reconciliation",
        "",
        "_Local demo. Customers and amounts are fake._",
        "",
        f"Planning date: {result.as_of.isoformat()}.",
        f"Week of {result.week_start.isoformat()} to {result.week_end.isoformat()}.",
        "",
        "## Summary",
        "",
        f"- Invoices in the export: {len(result.invoices)}",
        f"- Invoices with no flags: {len(result.clean)}",
        f"- Findings: {len(result.findings)}",
        f"- Open balance on unpaid or overdue invoices: {outstanding}",
        "",
        "Findings by type:",
        "",
    ]
    for code in ("unpaid", "overdue", "duplicate_charge", "amount_mismatch", "unsynced_invoice", "unmatched_payment"):
        lines.append(f"- {code}: {len(by_code.get(code, []))}")

    lines += ["", "## Invoices that look clean", ""]
    if not result.clean:
        lines.append("_None._")
    else:
        for inv in result.clean:
            lines.append(f"- {inv.invoice_id} {inv.customer} — {inv.amount} {inv.currency}")

    lines += ["", "## Findings", ""]
    if not result.findings:
        lines.append("_None._")
    else:
        for finding in result.findings:
            lines += [
                f"### {finding.invoice_id} — {finding.code} ({finding.severity})",
                "",
                finding.message,
                "",
            ]
    lines.append("")
    return "\n".join(lines)


def write_outputs(result: Reconciliation, output: Path) -> Path:
    output.mkdir(parents=True, exist_ok=True)
    (output / "weekly_summary.md").write_text(render_report(result), encoding="utf-8")
    fieldnames = [
        "severity",
        "code",
        "invoice_id",
        "customer",
        "invoice_amount",
        "payment_total",
        "ledger_total",
        "message",
    ]
    with (output / "findings.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for finding in result.findings:
            writer.writerow(
                {
                    "severity": finding.severity,
                    "code": finding.code,
                    "invoice_id": finding.invoice_id,
                    "customer": finding.customer,
                    "invoice_amount": f"{finding.invoice_amount:.2f}",
                    "payment_total": f"{finding.payment_total:.2f}",
                    "ledger_total": f"{finding.ledger_total:.2f}",
                    "message": finding.message,
                }
            )
    return output
