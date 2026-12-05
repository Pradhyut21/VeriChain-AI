# Third-party notices

Original VeriChain AI software is covered by the [MIT License](LICENSE). Third-party dependencies, models and data retain their own terms.

## AVeriTeC evaluation material

The evaluator fetches the development split of [AVeriTeC](https://fever.ai/dataset/averitec.html) by Michael Schlichtkrull, Zhijiang Guo and Andreas Vlachos from the [pinned author release](https://github.com/MichSchli/AVeriTeC/tree/7c62d1ec8df3fb560d6efe2b85fa191135636f81). AVeriTeC and its derived material in the [report](benchmark/results/REAL_EVIDENCE.md), [summary](benchmark/results/real-evidence-summary.json) and [per-row predictions](benchmark/results/real-evidence-predictions.jsonl) retain the [CC BY-NC 4.0 terms](https://creativecommons.org/licenses/by-nc/4.0/).

VeriChain filters rows to those with eligible source excerpts and adds model predictions, metrics and original case-review commentary. The retained artifacts include dataset row indices, reference verdicts, claim categories and source hostnames. The evaluation fetches full claim texts, excerpts and weights for local use. The [NLI DeBERTa v3 xsmall model](https://huggingface.co/cross-encoder/nli-deberta-v3-xsmall) (Apache-2.0) runs via ONNX Runtime and Tokenizers.

## Dependencies

The original project code lives in the application, infrastructure, tests and benchmark paths in this repository. The project reviewed earlier work and other hackathon projects as references. Generated procurement materials are labelled synthetic. See the [research review](RESEARCH.md) and [contribution disclosure](HACKATHON_CONTRIBUTIONS.md).

| Component | Use and license source |
| --- | --- |
| Next.js, React, shadcn/ui, Radix Slot | Application and components. MIT. [Next.js](https://github.com/vercel/next.js/blob/canary/license.md), [React](https://github.com/facebook/react/blob/main/LICENSE), [shadcn/ui](https://github.com/shadcn-ui/ui/blob/main/LICENSE.md), [Radix](https://github.com/radix-ui/primitives/blob/main/LICENSE) |
| Tailwind CSS, Motion, Recharts, TanStack Query | Styling, timeline, charts and server state. MIT. [Tailwind](https://github.com/tailwindlabs/tailwindcss), [Motion](https://github.com/motiondivision/motion), [Recharts](https://github.com/recharts/recharts), [TanStack Query](https://github.com/TanStack/query) |
| React Flow, Lucide | Graph UI (MIT) and icons (ISC-based license with upstream notices). [xyflow license](https://github.com/xyflow/xyflow/blob/main/LICENSE), [Lucide license](https://github.com/lucide-icons/lucide/blob/main/LICENSE) |
| TypeScript, ESLint, Prettier, Vitest, Playwright | Development. TypeScript and Playwright Apache-2.0. ESLint, Prettier and Vitest MIT. [TypeScript](https://github.com/microsoft/TypeScript), [Playwright](https://github.com/microsoft/playwright), [ESLint](https://github.com/eslint/eslint), [Prettier](https://github.com/prettier/prettier), [Vitest](https://github.com/vitest-dev/vitest) |
| FastAPI, Pydantic, httpx, pypdf | Python runtime. FastAPI and Pydantic MIT, httpx BSD-3-Clause, pypdf BSD-3-Clause. [FastAPI](https://github.com/fastapi/fastapi), [Pydantic](https://github.com/pydantic/pydantic), [httpx](https://github.com/encode/httpx), [pypdf](https://github.com/py-pdf/pypdf) |
| Axum, Tokio, Serde, sha2, rusqlite, serde_jcs | Core runtime. [Axum MIT](https://github.com/tokio-rs/axum/blob/main/axum/LICENSE), [Tokio MIT](https://github.com/tokio-rs/tokio/blob/master/LICENSE), [Serde MIT/Apache-2.0](https://github.com/serde-rs/serde), [RustCrypto MIT/Apache-2.0](https://github.com/RustCrypto/hashes), [rusqlite MIT](https://github.com/rusqlite/rusqlite), [serde_jcs](https://crates.io/crates/serde_jcs) |
| SQLite | Local persistence, public domain. [SQLite copyright](https://www.sqlite.org/copyright.html) |
| FAISS, SentenceTransformers, all-MiniLM-L6-v2 | Optional semantic ranking. [FAISS MIT](https://github.com/facebookresearch/faiss), [SentenceTransformers Apache-2.0](https://github.com/huggingface/sentence-transformers), [default model Apache-2.0](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) |
| Gemini and Groq | Optional hosted inference adapters under provider and selected model terms. [Gemini](https://ai.google.dev/gemini-api/terms), [Groq](https://groq.com/terms-of-use/) |

Cargo and npm resolve from checked-in lockfiles. Python specifies direct dependencies in requirements files. Package-level copies of upstream licenses travel with installed packages. Keep the relevant notices when packaging or redistributing code or images. See the [dataset card](DATASET_CARD.md) for supplementary data terms.
