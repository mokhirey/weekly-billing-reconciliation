# Weekly billing reconciliation

A Python script that compares a set of invoices, payments, and an accounting-ledger export, then writes a weekly summary of what does not line up.

The customers and amounts in `data/` are made up. The script only reads CSVs you give it. It does not log into an accounting system or change any records.

## Problem

Once a week I sit down with three exports — invoices, payments, and the ledger — and try to see if they agree. Doing that by eye is how a duplicate charge, an overdue invoice, or an invoice that never posted gets missed until someone follows up.

I wanted a local script that would read the three files, flag the mismatches, and give me a short summary I could actually use.

## What it does

It loads the three CSVs and, for each invoice, checks:

- Unpaid invoices, including ones that are not due yet
- Overdue invoices (unpaid, or still carrying a balance, after the due date)
- Duplicate charges — two payments with the same date, amount, and method, or the same payment id more than once
- Amount mismatches — payments that do not add up to the invoice, or a ledger total that does not match the invoice
- Invoices that never appear in the ledger export

It also flags a payment that does not match any invoice. It then writes a markdown weekly summary and a findings CSV.

It will not post, void, or refund anything. That is intentional.

## How to run

Python 3.11+, no third-party packages.

```bash
cd weekly-billing-reconciliation

# Bundled synthetic demo (week of 2026-03-02, planned as of 2026-03-06)
python3 -m billing_reconciliation demo

python3 -m billing_reconciliation run \
  --data data \
  --output output \
  --as-of 2026-03-06

python3 -m unittest discover -s tests -v
```

Open `output/weekly_summary.md` first, then `output/findings.csv`.

If you swap in real exports, keep them out of git and match the column names in `data/README.md`.

## Result

I ran the demo against seven fake invoices, six payments, and six ledger rows, planned as of March 6, 2026 (the week of March 2–8). This is what the script actually flagged — not a claim about any real books:

- Riverbend Studio (INV-1101) comes through clean: invoice, payment, and ledger all show $2,400.00
- Pine & Co (INV-1102) is unpaid, with $1,850.00 due March 13, so it is not overdue yet
- Atlas Legal (INV-1103) is unpaid and overdue; $3,200.00 was due February 20
- Northlight Design (INV-1104) has two card payments of $1,500.00 on the same day, so the script flags a duplicate charge and an amount mismatch ($3,000.00 paid against a $1,500.00 invoice)
- Maple Court Advisors (INV-1105) paid $1,750.00 against a $2,000.00 invoice, leaving a $250.00 balance that is overdue as of March 4
- Cobalt Press (INV-1106) was paid in full at $4,100.00 but never appears in the ledger export
- Bright Channel Media (INV-1107) was paid at the invoice amount of $980.00, but the ledger is posted at $1,080.00

The summary also rolls up an open balance of $5,300.00 on the unpaid and overdue invoices (Atlas Legal, Pine & Co, and the remaining Maple Court balance).
