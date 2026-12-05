# TrustBench measured results

| System | Cases | Accuracy | Macro F1 | Unsafe approvals | p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| A · Basic LLM | Not run | — | — | — | — |
| B · Evidence-grounded RAG | Not run | — | — | — | — |
| B0 · Retrieval proxy | 252 | 48.0% | 34.1% | 79.9% | 58.84 |
| C · VeriChain | 252 | 100.0% | 100.0% | 0.0% | 1615.37 |

- Synthetic patterns and labels exercise this policy only. Measurements do not generalize to real procurement.
- B0 is a deterministic retrieval proxy. Its latency excludes HTTP transport and storage.
- A and B require a live provider. Any live comparison uses the intersection of successful calls.
- Citation correctness validates file/anchor provenance. It does not establish source authenticity or entailment.
