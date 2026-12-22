# Webhook Design

Version 1 | 24 November 2026 | Written by: Developer C

## Purpose

A webhook is a message that the UPI provider sends to us when a payment changes. This document explains how we receive it.

## Receiving a message

- Check the signature, to prove that the message came from the provider.
- Save the message.
- Reply with success within 5 seconds.
- Update the payment.

## Late and repeated messages

- The provider may send the same message more than once. We use the message ID to ignore repeats.
- If an update fails, we try again up to 5 times.

## Order of work

The receiver comes first. Retry and duplicate handling is a separate task that builds on the receiver code.
