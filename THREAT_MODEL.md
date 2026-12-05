# Threat model

VeriChain runs as a local, operator-trusted procurement prototype. The browser submits evidence and assertions. Rust owns the decision policy and ledger. Processing never pays a supplier or advances an ERP record.

| Threat | Implemented control | Residual limit |
| --- | --- | --- |
| Instructions inside a document | Bounded structured extraction, no document-supplied tool or policy execution, system/provider message separation, pattern screening, and validating exact returned quotes | Pattern screening does not detect every paraphrase and a model can still misclassify a claim |
| Fabricated evidence or reviewer identity | Content hash, locator, case reference matching, mandatory record types, approval-role check, and outcome attestation | A valid file can still lie. Authentic issuer signatures, authenticated reviewers and external reconciliation are outside this prototype |
| Policy bypass | Core requires a service credential, loads local policy, validates inputs and independently checks vendor, amount, currency, dates, approval, commercial evidence and duplicates | The intelligence service is a trusted evidence parser. A compromised parser can fabricate accepted evidence facts. Restrict core network access and credentials |
| Ledger writes racing | SQLite immediate transactions, unique receipts and event keys, and append-only HTTP API | A host administrator can directly edit SQLite. Store checkpoints with an independently controlled party |
| Editing or deleting an audit record | Ordered hash verification and optional externally held checkpoint | A full rehash or tail truncation beyond the checkpoint can evade detection. SHA-256 proves integrity under the anchor assumptions |
| Malicious file and resource exhaustion | Extension and parsing rules, 2 MiB per document, bounded extracted records, request timeouts, and core body cap | PDF decoding is not sandboxed. Run with OS resource limits before accepting hostile public uploads |
| Sensitive document disclosure | Loopback default, explicit provider selection, token kept out of requests to third-party providers, SQLite local storage | Provider mode transmits selected excerpts. At-rest encryption, access controls, retention and redaction require deployment configuration |
| Outcome poisoning | Separate synthetic and reported cohorts, one immutable outcome per case, explicit attestation, prior smoothing | Operator trust remains necessary. A compromised operator can still poison the reported cohort |

The application is intended to surface evidence and recommend a disposition. A production deployment should put user and tenant authentication in front of the APIs, bind approved facts to authenticated sources, protect core credentials in a secret store, and publish checkpoint digests through an independently controlled channel.
