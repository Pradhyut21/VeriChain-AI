# API reference

The local browser reaches FastAPI through the Next.js same-origin rewrite. FastAPI exposes OpenAPI at `/openapi.json` and `/docs`. FastAPI errors use `{"error":{"code":"…","message":"…"}}` and add validation paths where applicable.

## Intelligence API

| Method and path | Contract |
| --- | --- |
| POST `/api/v1/documents` | Multipart field `file`. Accepts PDF, JSON, CSV and TXT. Returns UUID, filename, SHA-256, ingestion timestamp, suspicious-text flag and record count |
| POST `/api/v1/decisions` | Body below. Optional UUID `Idempotency-Key`. Returns the policy receipt, graph, reliability, cited excerpts, times, tokens and outcome if present |
| GET `/api/v1/decisions` | `limit` 1–100, `offset`, optional verdict. Newest summaries first |
| GET `/api/v1/decisions/{id}` | Full decision, sources, observable trace, recorded evidence conflict state and determining receipt findings when a reviewed outcome disagrees |
| GET `/api/v1/decisions/{id}/graph` | Typed graph nodes and labelled edges. A source node includes its original document locator and exact excerpt |
| POST `/api/v1/decisions/{id}/outcome` | Records one reviewer-attested disposition. An identical retry returns the same ledger event |
| GET `/api/v1/metrics` | Stored counts by verdict and feedback agreement for synthetic and reviewer-reported cohorts |
| GET `/api/v1/benchmarks` | Historical local metrics, safety regression counters, and independently labelled evidence benchmark when available |
| GET `/api/v1/ledger/events` | `before` sequence cursor, `limit` 1–100 |
| GET `/api/v1/ledger/verify` | Current integrity result, verified head, optional trusted checkpoint, error if any |
| GET `/api/v1/scenarios` | Available labelled synthetic scenarios |
| POST `/api/v1/scenarios/{scenario}/run` | Creates a new isolated purchase reference. Optional UUID `Idempotency-Key` |
| GET `/health` | API readiness and core reachability |

Decision request example:

```json
{
  "request_reference": "PO-1048",
  "vendor": "Atlas Supply",
  "amount_minor": 1245000,
  "currency": "USD",
  "document_ids": ["0cb9c6ca-6df0-4777-8a7f-6fe1b533a097"],
  "synthetic": false
}
```

A synthetic evaluation may include ISO `as_of`. Integers represent monetary minor units. This policy supports USD. The example's single document is insufficient for approval.

Verified outcome example:

```json
{
  "observed_decision": "REVIEW",
  "reviewer": "Finance reviewer",
  "verification_reference": "reconciliation/1048",
  "verified": true
}
```

## Trust core API

Except health, routes require the internal `x-core-token` header. The Python `CoreRequest` and Rust `policy::Request` serialize matching fields. The Python `CoreReceipt` validates the Rust response before storing it. The smoke suite exercises the contract across processes.

| Method and path | Contract |
| --- | --- |
| POST `/v1/policy/evaluate` | Typed decision ID, request reference, vendor, integer amount, currency, date, synthetic scope, evidence records and verifier findings. Returns authoritative verdict, findings, policy digest, ledger sequence and hash |
| POST `/v1/ledger/append` | Limited to outcome events bound to an existing receipt and synthetic scope. Requires reviewer, verification reference and disposition |
| GET `/v1/ledger/events` | Newest-first, cursor-paginated chain events |
| GET `/v1/ledger/verify` | Canonical hash, sequence, previous hash and configured checkpoint verification |
| GET `/v1/receipts/{id}` | Core decision receipt |
| GET `/health` | Service liveness |

Invalid JSON is rejected. Invalid mandatory configuration prevents startup. Duplicate purchase references block subsequent distinct decisions in the same synthetic or reported scope. Reusing an idempotency key with different input returns a conflict.
