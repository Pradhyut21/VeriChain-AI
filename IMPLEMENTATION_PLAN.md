# Implementation plan

1. Verify the SNH-AI-05 checklist, inspect the existing public repositories and read the winning project writeups. Document reusable patterns and licenses before integrating dependencies. See [research notes](RESEARCH.md).
2. Establish the smallest completed workflow. Ingest five evidence records, enforce versioned Rust rules, and seal one receipt atomically in SQLite.
3. Cover the initial failure modes. Exercise contradictory quotes, missing finance approval, outdated policy, invalid input, unauthorized suppliers, forged document instructions and duplicate submissions.
4. Add the Decision Lab, exact source excerpts, timeline, review queue, audit verification and outcome feedback.
5. Generate TrustBench and compare measured held-out predictions. Keep provider-backed systems unmeasured when keys are unavailable and distinguish the offline retrieval baseline by name.
6. Document deployment, check the native services and browser, and prepare the demo in the official format. Keep measured results with their predictions.

Production follow-on work includes authenticated source intake, reviewer identities and tenant isolation, remote checkpoint anchoring, policy governance, and evaluation using independently labelled evidence.
