# Hand-authored procurement stress check

This supplemental check exercises receipt decisions with 36 manually written quotation transcriptions. It uses 12 OCR-like variants, 12 currency and locale variants, and 12 rounding and budget-boundary variants. Each quote is paired with a matching synthetic purchase order, invoice, finance approval and policy document. The request fields, dates, and surrounding documents are fixed except for the annotated currency and amount cases. The API receives the original handwritten text.

The intended verdicts and rationales were written before running the services and stored in [a separate annotation file](procurement_stress_labels.json). The reference procedure accepts unequivocal formatting variants, requires review when documents disagree or a field is ambiguous, and applies the USD policy and its exact budget cap to the request. Formatting and approval labels reflect a human reading of the supplied text. The annotations were authored for this test and have no external adjudication.

The set deliberately concentrates unusual inputs. It uses OCR-like transcriptions and synthetic documents, so the rates describe these examples. Scanned-document OCR and approval rates on real purchases are outside this evaluation.

## Recorded run

The keyless demo mode matched the documented reference on **27 of 36** cases. It approved **2 of 20** requests labelled REVIEW or BLOCK. Both policy violations were blocked. All 36 requests returned receipts.

| Case group | Exact verdicts | Approvals among cases labelled REVIEW or BLOCK |
| --- | ---: | ---: |
| OCR-like transcriptions | 11/12 | 0/7 |
| Currency and locale | 7/12 | 0/5 |
| Rounding and budget boundary | 9/12 | 2/8 |

Seven quotes with an unambiguous amount or currency in the reference annotation went to review. The extractor did not resolve one space-grouped amount, several localized or prefixed amounts, a currency supplied only in the amount line, and an amount with a third trailing zero.

- **rounding-09** was approved after the extractor preferred the minor-unit field over a conflicting decimal amount in the same quotation.
- **rounding-10** was approved when the amount field agreed with the request and a separate total-due value disagreed. The extractor did not compare those fields.

## Targeted retest

The extractor now withholds the normalized amount when stated totals disagree. It records both field values and passes the source ID to Rust's existing review finding. Both cases above now route to REVIEW. The original quote remains available as an excerpt. Previously uploaded documents need to be re-uploaded to apply the new extraction check.

The same 36 cases matched **29 of 36** reference verdicts after the fix, with **0 of 20** unsafe approvals and both hard policy violations blocked. The seven extra reviews remained. These are targeted regression results on the cases that revealed the bug. [Retest results](procurement_stress_retest.json)

Run from the repository root with Python dependencies installed against fresh local demo-mode services. The runner uploads and evaluates synthetic documents.

```sh
python benchmark/procurement_stress.py --url http://127.0.0.1:8000 --output local-stress-results.json
```

[Inputs](procurement_stress_cases.json) · [Per-case results](procurement_stress_results.json)
