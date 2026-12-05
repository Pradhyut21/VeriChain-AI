# Architecture

```mermaid
flowchart LR
    W[Next.js workspace] -->|same-origin JSON or multipart| A[FastAPI intake and orchestration]
    A --> D[(Evidence and decision SQLite)]
    A --> R[Deterministic extraction and ranked retrieval]
    R --> N[Structured verification]
    N -. optional quoted checks .-> L[Gemini or Groq]
    N -->|typed case and evidence| C[Rust Axum policy boundary]
    P[Versioned procurement policy] --> C
    C --> H[(Receipt and SHA-256 ledger SQLite)]
    K[Independent checkpoint file] -. verification .-> H
    C -->|sealed receipt| A
    W -->|reviewer-attested outcome| A
    A -->|audited outcome| C
    D --> S[Future reliability estimate]
```

| Location | Responsibility |
| --- | --- |
| `apps/web` | Next.js workspace, graph, inspector, review cases, ledger and TrustBench |
| `services/intelligence/verichain` | Intake, source provenance, normalized evidence, ranking, verification, graph, durable request state, and calibration |
| `services/trust-core` | Typed policy inputs, independent procurement rules, receipt idempotency and ledger integrity |
| `services/trust-core/policies` | Deployment-owned procurement policy. Each receipt records its version and canonical digest |
| `benchmark` | Seeded synthetic generator, separated labels, measured predictions and summaries |
| `scripts` | Acceptance suite through the deployed HTTP interfaces |

## Decision lifecycle

1. Intake extracts structured fields and retains the exact supporting text as emitted by extraction. Each record has a document UUID, raw-document SHA-256, ingestion time, document date where available, and locator.
2. Keyword retrieval prioritizes matching purchase references and terms. FAISS cosine reranking is optional. All records still reach mandatory policy checks so ranking cannot hide a conflicting document.
3. The structured verifier compares equivalent normalized attributes. A configured JSON-capable provider can add source-quoted natural-language contradictions. Suspicious material is flagged and excluded from the provider prompt. Evidence and provider output are data throughout.
4. FastAPI persists the prepared core request before making the policy call. Retries with the same decision ID and fingerprint reuse that request. Rust authenticates the calling service, validates the structure, loads its own policy, independently checks commercial evidence, and returns `APPROVE`, `REVIEW` or `BLOCK`.
5. Rust writes the receipt and decision event under one immediate SQLite transaction. FastAPI stores the graph, reliability, receipt and observable execution trace. A lost response can be retried with the same ID. There is a brief cross-service gap while the Rust receipt exists and the FastAPI projection is pending.
6. Reviewer-attested feedback writes an idempotent outcome into the Rust ledger, then updates the FastAPI projection. Reliability starts at 95%, subtracts named evidence penalties and combines the result with prior correct/incorrect verdict observations. Updates are scoped by synthetic status, verdict and raw-score bucket, with a ten-observation prior.

## Integrity model

Each event is RFC 8785 JSON Canonicalization Scheme serialization of sequence, UTC timestamp, previous hash, kind, reference, and payload. The payload binds the policy and canonical core request fingerprints on decision events. A SHA-256 digest links each event to the next one. Sequence and uniqueness constraints and immediate transactions serialize concurrent writes.

Ledger verification also checks the Rust receipt bodies against their sealed decision events and detects missing or orphaned receipts. The FastAPI projection contains additional unsealed UI data such as extracted source excerpts, timeline durations and calibration. It can be cross-checked with the stored core receipt.

Capture a known-good `head` from the verification endpoint and copy it through a trusted channel to independently controlled storage. Start Rust with `LEDGER_CHECKPOINT_FILE` pointing to the read-only JSON object. The file contains `sequence` and `hash`. A later chain can extend the checkpoint. The verifier rejects a missing or mismatched checkpoint and refuses to start on a damaged database. A checkpoint only proves the anchored prefix. It cannot detect deletion or wholesale replacement of an unanchored suffix.

## Safety and performance

The workflow has one bounded provider call per decision, capped records and uploads, and bounded HTTP deadlines. SQLite uses WAL and a busy timeout. The local deployment has one writer service per database. There is no distributed transaction, no payment execution, and no production OCR. See the [threat model](THREAT_MODEL.md) for trust assumptions.
