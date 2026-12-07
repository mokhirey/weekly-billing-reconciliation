from __future__ import annotations

import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

from billing_reconciliation.engine import reconcile, week_bounds
from billing_reconciliation.loaders import load_invoices, load_ledger, load_payments
from billing_reconciliation.report import write_outputs

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
AS_OF = date(2026, 3, 6)


class LoadTests(unittest.TestCase):
    def test_sample_loads(self):
        invoices = load_invoices(DATA / "fake_invoices.csv")
        payments = load_payments(DATA / "fake_payments.csv")
        ledger = load_ledger(DATA / "fake_ledger.csv")
        self.assertEqual(len(invoices), 7)
        self.assertEqual(len(payments), 6)
        self.assertEqual(len(ledger), 6)
        self.assertTrue(all(inv.amount == inv.amount.quantize(Decimal("0.01")) for inv in invoices))


class WeekTests(unittest.TestCase):
    def test_week_containing_friday_march_6(self):
        start, end = week_bounds(AS_OF)
        self.assertEqual(start, date(2026, 3, 2))
        self.assertEqual(end, date(2026, 3, 8))
        self.assertEqual(AS_OF.weekday(), 4)  # Friday


class ReconcileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        invoices = load_invoices(DATA / "fake_invoices.csv")
        payments = load_payments(DATA / "fake_payments.csv")
        ledger = load_ledger(DATA / "fake_ledger.csv")
        cls.result = reconcile(invoices, payments, ledger, AS_OF)
        cls.by_invoice = {}
        for finding in cls.result.findings:
            cls.by_invoice.setdefault(finding.invoice_id, []).append(finding)

    def test_riverbend_is_clean(self):
        ids = {inv.invoice_id for inv in self.result.clean}
        self.assertIn("INV-1101", ids)
        self.assertNotIn("INV-1101", self.by_invoice)

    def test_pine_is_unpaid_not_overdue(self):
        findings = self.by_invoice["INV-1102"]
        codes = {f.code for f in findings}
        self.assertIn("unpaid", codes)
        self.assertNotIn("overdue", codes)

    def test_atlas_is_overdue(self):
        findings = self.by_invoice["INV-1103"]
        codes = {f.code: f for f in findings}
        self.assertIn("overdue", codes)
        self.assertNotIn("unpaid", codes)
        self.assertGreater(codes["overdue"].invoice_amount, 0)

    def test_northlight_duplicate_charge(self):
        findings = self.by_invoice["INV-1104"]
        codes = {f.code for f in findings}
        self.assertIn("duplicate_charge", codes)
        self.assertIn("amount_mismatch", codes)
        dupe = next(f for f in findings if f.code == "duplicate_charge")
        self.assertEqual(dupe.payment_total, Decimal("3000.00"))

    def test_maple_court_underpayment(self):
        findings = self.by_invoice["INV-1105"]
        codes = {f.code: f for f in findings}
        self.assertIn("amount_mismatch", codes)
        self.assertIn("overdue", codes)
        self.assertEqual(codes["amount_mismatch"].payment_total, Decimal("1750.00"))
        self.assertEqual(codes["amount_mismatch"].invoice_amount, Decimal("2000.00"))

    def test_cobalt_never_synced(self):
        findings = self.by_invoice["INV-1106"]
        codes = {f.code: f for f in findings}
        self.assertIn("unsynced_invoice", codes)
        self.assertEqual(codes["unsynced_invoice"].payment_total, Decimal("4100.00"))
        self.assertEqual(codes["unsynced_invoice"].ledger_total, Decimal("0.00"))
        self.assertNotIn("amount_mismatch", codes)

    def test_bright_channel_ledger_amount_mismatch(self):
        findings = self.by_invoice["INV-1107"]
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].code, "amount_mismatch")
        self.assertEqual(findings[0].ledger_total, Decimal("1080.00"))
        self.assertEqual(findings[0].invoice_amount, Decimal("980.00"))
        self.assertEqual(findings[0].payment_total, Decimal("980.00"))

    def test_writes_summary_and_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = write_outputs(self.result, Path(tmp))
            report = (out / "weekly_summary.md").read_text(encoding="utf-8")
            self.assertIn("Riverbend Studio", report)
            self.assertIn("duplicate_charge", report)
            self.assertIn("Cobalt Press", report)
            self.assertIn("Week of 2026-03-02 to 2026-03-08", report)
            self.assertTrue((out / "findings.csv").exists())


if __name__ == "__main__":
    unittest.main()
