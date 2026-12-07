from __future__ import annotations

import argparse
import sys
from collections import Counter
from datetime import date, datetime
from pathlib import Path

from .engine import reconcile
from .loaders import load_invoices, load_ledger, load_payments
from .report import write_outputs

PACKAGE_ROOT = Path(__file__).resolve().parent.parent
DATA = PACKAGE_ROOT / "data"
DEFAULT_OUTPUT = PACKAGE_ROOT / "output"


def _parse_date(value: str) -> date:
    return datetime.strptime(value, "%Y-%m-%d").date()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Compare invoices, payments, and a ledger export and write a weekly billing summary."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    run_p = sub.add_parser("run", help="Read CSVs and write a weekly summary.")
    run_p.add_argument("--data", type=Path, default=DATA)
    run_p.add_argument("--output", "-o", type=Path, default=DEFAULT_OUTPUT)
    run_p.add_argument(
        "--as-of",
        type=_parse_date,
        default=None,
        help="Planning date (YYYY-MM-DD). Defaults to today. Use a fixed date for demos and tests.",
    )

    demo_p = sub.add_parser("demo", help="Run the bundled synthetic sample and print a short summary.")
    demo_p.add_argument("--output", "-o", type=Path, default=DEFAULT_OUTPUT)
    return parser


def _execute(data_dir: Path, output_path: Path, as_of: date) -> int:
    invoices_path = data_dir / "fake_invoices.csv"
    payments_path = data_dir / "fake_payments.csv"
    ledger_path = data_dir / "fake_ledger.csv"
    for path in (invoices_path, payments_path, ledger_path):
        if not path.exists():
            print(f"Input not found: {path}", file=sys.stderr)
            return 1
    invoices = load_invoices(invoices_path)
    payments = load_payments(payments_path)
    ledger = load_ledger(ledger_path)
    result = reconcile(invoices, payments, ledger, as_of)
    write_outputs(result, output_path)
    counts = Counter(f.code for f in result.findings)
    print(f"Read {len(invoices)} invoice(s), {len(payments)} payment(s), {len(ledger)} ledger row(s).")
    print(f"Week of {result.week_start.isoformat()} to {result.week_end.isoformat()} (as of {as_of.isoformat()}).")
    print(f"Clean invoices: {len(result.clean)}")
    print(f"Findings: {len(result.findings)} ({', '.join(f'{k}={v}' for k, v in sorted(counts.items())) or 'none'})")
    print(f"Wrote {output_path / 'weekly_summary.md'}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "demo":
        return _execute(DATA, args.output, date(2026, 3, 6))
    as_of = args.as_of or date.today()
    return _execute(args.data, args.output, as_of)


if __name__ == "__main__":
    raise SystemExit(main())
