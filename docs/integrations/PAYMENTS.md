# Payments (P4.2)

How money reaches an invoice, what each channel needs and what is still open.

## Flow

```
citizen/officer ── POST …/pay/ {channel} ──► payment row INITIATED (before the redirect)
        │                                          │ gateway.initiate()
        ▼                                          ▼
 provider's hosted page ◄──────────────── redirect_url
        │  pays / fails / cancels
        ├── browser ──► GET /api/v1/finance/return/{channel}/  ─┐
        └── server  ──► POST /api/v1/finance/callbacks/{channel}/ ─┤  both end in
                                                                   ▼
                          confirm_with_query(): gateway.query() checks status, amount,
                          currency (BDT) and our merchant reference (payment_no)
                                                                   ▼
        apply_success(): lock the invoice → invoices._settle (paid hooks, Mushak-6.3,
        invoice.paid) → receipt RCP-YYYY-NNNNNN → event payment.received
```

* An invoice is marked paid **only** after the gateway's own server-side `query()` agrees; the
  browser and the callback are hints. A mismatch is `FAILED` with `AMOUNT_MISMATCH`,
  `CURRENCY_MISMATCH`, `REFERENCE_MISMATCH` or `TXN_MISSING` and alerts holders of
  `reconciliation.manage` (event `payment.mismatch`).
* Idempotent: `(channel, gateway_txn_id)` is unique, a payment already SUCCESS answers a repeated
  callback with 200 and no side effect, one active online attempt per invoice, `Idempotency-Key`
  honoured on `POST …/pay/`.
* The poller (`finance.poll_payments`, every 5 minutes) queries online payments older than 2
  minutes and cancels those still undecided after 60 minutes.
* The browser's return parameters never end a payment: only the provider's own `query()` (or the
  60-minute expiry) does. A payment we had given up on (failed, cancelled, expired, replaced) is
  asked again by callbacks and by the poller for 24 hours; a SUCCESS there is recorded as
  `LATE_SUCCESS` (the invoice is paid if still open) and alerted.
* Bank slips: the person who recorded a slip cannot verify it (maker-checker, `BANK_SAME_PERSON`);
  approval re-checks the amount against the invoice balance; a rejected slip frees its number so a
  corrected slip can be submitted; a slip image must be a file the recorder uploaded.
* A payment that succeeds after the invoice was paid some other way is kept as SUCCESS with
  `failure_code=OVERPAYMENT` and an alert (refunds are P4.3).
* Counter cash (`payment.record_counter`) takes the exact balance and is SUCCESS at once. A bank
  deposit slip waits `PENDING` until a user holding **both** `payment.record_counter` and
  `reconciliation.manage` verifies or rejects it.
* Reversal (`payment.reverse`, with a reason): the invoice returns to UNPAID/PARTIAL, paid hooks
  recompute the renewal cycle, the Mushak-6.3 is cancelled (the serial stays), the payment and
  its receipt stay, marked reversed.
* Money is `Decimal` BDT. Every channel charges the invoice total including VAT/Tax; the payment
  layer never recomputes an amount.

## Channel status

| Channel | Mock (`PAYMENT_MODE=mock`) | Real adapter | Real tested |
| --- | --- | --- | --- |
| bKash | ✔ tested | structure only, `TODO(PAYMENT-DOCS)` | ✘ no credentials |
| Nagad | ✔ tested | structure only, `TODO(PAYMENT-DOCS)` | ✘ no credentials |
| Rocket | ✔ tested | routes through SSLCommerz by default; direct route `TODO(PAYMENT-DOCS)` | ✘ |
| SSLCommerz | ✔ tested | structure only, `TODO(PAYMENT-DOCS)` | ✘ no credentials |
| Counter cash | n/a | n/a (staff record it) | ✔ tested |
| Bank deposit | n/a | n/a (slip, then verification) | ✔ tested |

No real adapter guesses an endpoint, field name or signature scheme: until it is written from the
provider's official documentation it raises `PaymentDocsRequired`. A channel is offered to payers
only when `PAYMENT_<CHANNEL>_ENABLED=true` **and** its credentials are set. Contract tests
(`apps/finance/tests/test_payment_contracts.py`) run against recorded sandbox responses placed in
`backend/integrations/payments/fixtures/<channel>/*.json`; they are skipped until those exist.

## Mock gateway

`PAYMENT_MODE=mock` (the default in dev and demos): the hosted page
`/api/v1/finance/mock-gateway/checkout/{payment_no}/` shows the channel, amount and four buttons:
**Success / Fail / Cancel / Delay**. Success, Fail and Cancel record the outcome and deliver an
HMAC-signed callback to ourselves, then the browser goes back through the normal return view.
Delay leaves the payment PENDING; the mock provider reports it paid 60 seconds later, found by the
status poll or the poller. The page and the signing exist only in mock mode (404 otherwise).

## Configuration (names only, never commit values)

| Setting | Meaning |
| --- | --- |
| `PAYMENT_MODE` | `mock` (dev default) or `live`. **Production refuses to start with `mock`** unless `PAYMENT_ALLOW_MOCK=true` (a demo install): anyone could otherwise mark an invoice paid. `docker-compose.prod.yml` defaults to `live` |
| `PAYMENT_ALLOW_MOCK` | `true` only for a demo install of the production stack |
| `PAYMENT_BKASH_ENABLED`, `_BASE_URL`, `_APP_KEY`, `_APP_SECRET`, `_USERNAME`, `_PASSWORD` | bKash |
| `PAYMENT_NAGAD_ENABLED`, `_BASE_URL`, `_MERCHANT_ID`, `_MERCHANT_PRIVATE_KEY`, `_PG_PUBLIC_KEY` | Nagad |
| `PAYMENT_SSLCOMMERZ_ENABLED`, `_BASE_URL`, `_STORE_ID`, `_STORE_PASSWORD` | SSLCommerz |
| `PAYMENT_ROCKET_ENABLED`, `_ROUTE` (`sslcommerz` or `direct`), `_BASE_URL`, `_KEY` | Rocket |
| `PAYMENT_CALLBACK_ALLOWED_IPS` | optional `CHANNEL:ip,CHANNEL:ip` allow-list for callbacks |

## Go-live checklist (per channel)

1. DSCC opens the merchant account; the provider gives the official integration documentation,
   sandbox credentials and the callback/IPN settings.
2. Write the adapter's `TODO(PAYMENT-DOCS)` parts from that documentation; record sandbox
   responses as fixtures and make the contract tests pass.
3. Put the credentials in the server's environment (never in git); register the callback URL
   `https://<host>/api/v1/finance/callbacks/<CHANNEL>/` and the return URL
   `https://<host>/api/v1/finance/return/<CHANNEL>/` with the provider; set the callback IP
   allow-list if the provider publishes its addresses.
4. `PAYMENT_MODE=live`, `PAYMENT_<CHANNEL>_ENABLED=true`; pay a small real invoice end to end and
   check the receipt, the Mushak-6.3 and the provider statement agree (reconciliation is P4.3).
5. Check no secret appears in the logs, the Payments page "provider data" view or API responses.

## Known limits

* Reversal adjusts the invoice, cancels its Mushak-6.3 and re-runs the cycle hook; it does **not**
  call the provider (the refund of real money is P4.3) and does not reopen an application that was
  already submitted.
* The mock gateway's payment numbers are guessable by design; it exists only in mock mode.

## Open questions

* **Rocket**: direct merchant API or through an aggregator (default: through SSLCommerz).
* Merchant accounts per channel and who at DSCC receives the settlements.
* Receipt PDF by e-mail: the notification layer has no attachments yet, so the e-mail carries a
  link to the "Payments" page where the receipt is downloaded (see CHANGELOG gaps).
