# VeriChain AI

Procurement decision assurance for SpectoV National Hackathon 2026, challenge **SNH-AI-05**. VeriChain checks purchase requests against source evidence and a versioned Rust policy, records a machine-readable audit receipt, then uses reviewer-attested outcomes to adjust later reliability estimates.

[Watch the three-minute submission demo](https://github.com/Pradhyut21/VeriChain-AI/releases/download/spectov-2026/VeriChain-AI-Final-Demo.mp4) · [Walkthrough](DEMO_SCRIPT.md) · [Submission entries](SUBMISSION.md)

## Evaluation results

- **Document stress tests.** We wrote 36 cases with OCR-like text, currency formats and rounding. Two quotes with conflicting totals were incorrectly approved. The targeted fix routed both to review on the same cases. Unsafe approvals fell from 2/20 to 0/20 among review-or-block cases. Seven extra reviews remained. [Original and retest results](benchmark/procurement_stress.md)
- **Risk and coverage on real claims.** The optional text decision gate was evaluated with train-frozen thresholds on the same eligible AVeriTeC development claims as the original run. At a 1% incorrect-support cap, even perfect support ranking would still send at least 74.2% of these cases to review. The report records the measured operating points, mixed-evidence failures and CPU latency. [Results](benchmark/results/AVERITEC_RISK_COVERAGE.md) · [Risk–coverage chart](benchmark/results/averitec-risk-coverage.svg) · [Reproduction protocol](benchmark/AVERITEC_PROTOCOL.md)
- **Procurement safety and reliability.** In the Quotation mismatch demo, Rust routes a structured amount conflict to `REVIEW`. The acceptance suite also exercises ledger tamper detection and post-decision feedback. The historical procurement regression uses project-authored synthetic cases. [Acceptance log](benchmark/results/smoke.json) · [Historical regression](benchmark/results/COMPARISON.md)
- **Original claim verification report.** The original NLI thresholds, majority-class diagnostic, and curated real cases remain in the historical report. AVeriTeC measures verification from supplied excerpts. Real procurement accuracy and open-web retrieval require separate evaluation. [Original results and case-by-case failure notes](benchmark/results/REAL_EVIDENCE.md)

## AI tools, data and libraries

- **Development:** OpenAI Codex assisted with implementation, evaluation, documentation, and presentation materials.
- **Runtime:** Next.js, React Flow and TanStack Query for the reviewer workspace. Python, FastAPI and Pydantic for evidence processing. Rust and Axum for policy. SQLite and SHA-256 for receipts and audit events. Gemini, Groq and FAISS are optional configurations. The recorded procurement checks used deterministic local rules.
- **Evaluation:** The project authored the synthetic procurement fixtures and labels. Independent AVeriTeC claims and publisher annotations came from Michael Schlichtkrull, Zhijiang Guo and Andreas Vlachos under CC BY-NC 4.0. We filtered the published development split, scored extractive evidence with pretrained DeBERTa v3 xsmall via ONNX Runtime, and added predictions and original case notes. The repository does not contain the source corpus, source excerpts, or model weights. [Dataset and paper](https://fever.ai/dataset/averitec.html) · [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) · [Third-party notices](THIRD_PARTY_NOTICES.md)

## Run locally with Docker Compose

Docker Compose is the quickest setup. It needs Docker with the Compose v2 plugin and uses the Rust 1.97 build image. Run from the repository root.

```sh
docker compose up --build -d --wait
```

Open [Decision Lab](http://localhost:3000/lab). Select **Standard purchase** or **Quotation mismatch**, run it, and open a source node to see the exact excerpt. Visit **Audit ledger → Verify ledger**. The default verifier is deterministic and uses no API key. Only port 3000 is published, bound to localhost. Compose stores the ledger and intelligence data in separate volumes.

For the AI-05 walkthrough, run **Quotation mismatch**. The inspector shows **Conflicting evidence** and **Routed to review**. Open the evidence graph and inspect the quotation and purchase order nodes. Record a different synthetic reviewed verdict and open **Error attribution**. The inspector shows the sealed verdict, reported outcome and the policy findings that determined the verdict, with links back to source evidence. A verdict mismatch alone leaves the underlying cause undetermined.

```sh
docker compose down
```

### Native Windows run

Requires Node 22, Rust with a linker, Python 3.12 or 3.13, and uv. Rust edition 2024 requires Rust 1.85 or newer. To match CI, install Rust 1.97 with `rustup toolchain install 1.97 --profile minimal`. Open three PowerShell terminals from the repository root. [Rust 2024 release notes](https://blog.rust-lang.org/2025/02/20/Rust-1.85.0/)

```powershell
# Terminal 1
Set-Location services/trust-core
cargo +1.97 run --locked
```

```powershell
# Terminal 2
Set-Location services/intelligence
uv venv
uv pip install -r requirements-dev.txt
uv run --no-project uvicorn verichain.app:app --host 127.0.0.1 --port 8000
```

```powershell
# Terminal 3
Set-Location apps/web
npm.cmd ci
npm.cmd run build
npm.cmd start
```

The service defaults are Rust at port 8001, FastAPI at 8000, and Next.js at 3000. Set `CORE_DB` and `VC_DB` to new absolute SQLite files to isolate a benchmark or acceptance run. FastAPI publishes its contract at [OpenAPI UI](http://127.0.0.1:8000/docs). For a backend host change, set `API_INTERNAL_URL` before building Next.js. On POSIX shells use the same commands with `cd`, `npm` and normal environment-variable exports.

## Try your own evidence

Enter a unique purchase reference, approved supplier such as `Atlas Supply`, and a USD amount. Supply separate purchase order, quotation, invoice, finance approval, and policy documents. This example is a quotation. Use the date the document was actually issued.

```json
{
  "kind": "quotation",
  "reference": "PO-1048",
  "issued_on": "2026-12-05",
  "vendor": "Atlas Supply",
  "currency": "USD",
  "amount": "12,450.00"
}
```

For a purchase order or invoice use `purchase_order` or `invoice` with the same fields. Finance approval uses `kind: approval`, `approval_role: finance`, `status: approved`, `reference`, and `issued_on`. Policy evidence uses `kind: policy`, `policy_version: procurement/1.0.0`, and `issued_on`. CSV uses the same headers. Text and text-layer PDFs use one `key: value` field per line. If a field is absent or inconsistent, Rust returns findings and sends the case to review or blocks it.

## Optional providers and retrieval

Set `VC_PROVIDER=gemini` or `VC_PROVIDER=groq`, `VC_MODEL` to a compatible JSON-capable model identifier, and the corresponding `GEMINI_API_KEY` or `GROQ_API_KEY`. In Compose use a local `.env` file copied from `.env.example`. Native runs read environment variables. In provider mode up to eight evidence excerpts are sent to the provider for quoted contradiction checks. Set `VC_FORCE_SYNTHETIC_DEMO=1` to keep synthetic cases keyless. Provider failure or ungrounded output sends an otherwise approvable case to review. Verify provider terms before sending your documents.

Keyword retrieval is the default. To enable optional semantic reranking in a native install, install `requirements-semantic.txt`, prepare a local SentenceTransformers model cache, and set `VC_SEMANTIC=1` with `VC_EMBEDDING_MODEL` naming the local model. FAISS builds a per-request cosine index. The ledger always evaluates the full evidence set.

## Verify and reproduce

| Check | Command |
| --- | --- |
| Full native test suite | `make test` or run the commands in the [CI workflow](.github/workflows/ci.yml) |
| API acceptance | `python scripts/smoke.py` with the development dependencies installed |
| Tamper acceptance | Add `--disposable-core-db PATH` only for a disposable core instance |
| Browser acceptance | With services running, run `npx playwright install chromium` and `npm run test:e2e` in `apps/web` |
| Reproduce the independent evidence evaluation | From the repository root, install `services/intelligence/requirements-real-benchmark.txt`, then run `python benchmark/real_claim_eval.py --cache var/real-evidence`. First run downloads the CC BY-NC 4.0 development data and pinned quantized DeBERTa model. The model variant requires an AVX2 CPU |
| Generate TrustBench | `python benchmark/generate_dataset.py` |
| Evaluate held-out cases | With fresh service databases, run `python benchmark/evaluate.py` using the intelligence virtualenv |
| Live LLM comparison | Keep the backend in deterministic mode. Configure provider credentials in the evaluation process only and use `--live-per-category 3` to cap each live baseline at 18 calls. The report includes the same subset for VeriChain. Use `--output` to save a distinct run |

- [Architecture](ARCHITECTURE.md), [API contracts](API_REFERENCE.md), [threat model](THREAT_MODEL.md)
- [Research and repository review](RESEARCH.md), [implementation plan](IMPLEMENTATION_PLAN.md), [contributions](HACKATHON_CONTRIBUTIONS.md), [third-party notices](THIRD_PARTY_NOTICES.md)
- [Dataset card](DATASET_CARD.md), [real-evidence comparison](benchmark/results/REAL_EVIDENCE.md), [case predictions](benchmark/results/real-evidence-predictions.jsonl), [historical synthetic regression](benchmark/results/COMPARISON.md), [acceptance log](benchmark/results/smoke.json)
- [Three-minute demo](DEMO_SCRIPT.md), [submission form draft](SUBMISSION.md), [changelog](CHANGELOG.md)

The SQLite prototype assumes a trusted local operator. User authentication, authenticated source documents and independently archived checkpoints are deployment requirements.

## License

Original VeriChain AI code is licensed under MIT. AVeriTeC-derived benchmark material retains its CC BY-NC 4.0 terms. [MIT license](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md)
