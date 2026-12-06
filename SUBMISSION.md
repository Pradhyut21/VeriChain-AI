# SpectoV submission entries

**Project title**

VeriChain AI

**Track and challenge**

AI track. SNH-AI-05, TrustChain AI.

**Problem statement**

Procurement reviewers must explain why a purchase should proceed, be blocked or go to review. Invoices, purchase orders and supplier quotes can disagree, and supporting documents can be missing or outdated. A reviewer needs the exact evidence and the rule behind a decision. An auditor needs a record that can be checked later.

**Proposed solution**

VeriChain AI checks procurement documents against a versioned approval policy. An evidence graph connects conflicts and policy findings to source excerpts. An independent rules service decides whether to approve, review or block and writes a tamper-evident receipt. Reviewers can attest a later outcome. The system records where it disagrees with the receipt and updates confidence estimates for future cases in that cohort.

**Architecture**

The browser sends evidence and a decision request to FastAPI. FastAPI extracts and normalizes evidence, records source locators and ranks candidate passages. Rust applies the policy and writes an atomic receipt and audit event to SQLite. The browser shows findings, exact excerpts, receipt verification and review. A separate SQLite store holds evidence and reviewed outcomes.

**Technologies used**

Next.js, TypeScript, React Flow, Tailwind CSS, TanStack Query, Python, FastAPI, Pydantic, Rust, Axum, SQLite, SHA-256, Docker Compose and GitHub Actions. The independent evaluation uses quantized DeBERTa v3 xsmall through ONNX Runtime and the AVeriTeC development split. The keyless procurement demo uses deterministic rules and keyword retrieval.

**Validated behavior**

We wrote 36 difficult procurement cases and found two unsafe approvals caused by conflicting totals in one quotation. The fix preserves both fields for the reviewer and routes the affected cases to review. The same-panel retest had zero unsafe approvals among 20 review-or-block cases. Seven extra reviews remained. The demo also shows altered-ledger detection and a reviewed outcome changing the next reliability estimate. [Stress test](benchmark/procurement_stress.md) · [Demo walkthrough](DEMO_SCRIPT.md)

**Evaluator links**

- [Source branch with the procurement fix](https://github.com/Pradhyut21/VeriChain-AI/tree/codex/averitec-calibration)
- [Three-minute demo MP4](https://github.com/Pradhyut21/VeriChain-AI/releases/download/spectov-2026/VeriChain-AI-Final-Demo.mp4)
- [Final presentation on Google Drive](https://docs.google.com/presentation/d/19JWmxqLF6B7c3Ne1fgXeQ9sSdzkfPaZr/edit)

**Before sending**

Confirm your registration ID and any portal-assigned project ID. The challenge code above identifies the problem statement. Set the presentation's Drive sharing to **Anyone with the link → Viewer** and check the link in a signed-out window. The form accepts a demo up to five minutes. Enter contact details directly on the official form. [Official submission form](https://snh.hiringspectov.com/submission/)
