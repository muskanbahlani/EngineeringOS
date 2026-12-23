# Payment Platform V2: Architecture Overview

Version 1 | 13 November 2026 | Written by: Tech Lead

## Main parts

- Payment API: receives card, UPI and refund requests
- Ledger: database tables that record every movement of money
- Webhook receiver: gets payment status messages from the UPI provider
- Reconciliation report: compares the ledger with the bank's records each day

## How a UPI payment works

- The customer starts a payment.
- The Payment API asks the provider to collect the money.
- The provider sends the result to the webhook receiver.
- The result is written to the ledger.

## Why we need a new ledger

The old transactions table keeps one row for each payment. It cannot show a refund as a separate money movement. The new ledger can.

## Double charges

Each payment request has an idempotency key. If the same key arrives twice, the API returns the first result and does not charge again.
