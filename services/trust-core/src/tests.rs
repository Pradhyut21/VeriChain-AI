use super::*;
use axum::{body::Body, http::Request as HttpRequest};
use serde_json::Value;
use std::sync::atomic::{AtomicUsize, Ordering};
use tower::ServiceExt;

static NEXT: AtomicUsize = AtomicUsize::new(0);

struct Database(PathBuf);
impl Drop for Database {
    fn drop(&mut self) {
        for suffix in ["", "-shm", "-wal"] {
            let _ = std::fs::remove_file(format!("{}{suffix}", self.0.display()));
        }
    }
}

fn setup() -> (Database, Arc<Core>, Request) {
    let database = Database(env::temp_dir().join(format!(
        "verichain-test-{}-{}.sqlite",
        std::process::id(),
        NEXT.fetch_add(1, Ordering::Relaxed)
    )));
    let policy: Policy =
        serde_json::from_str(include_str!("../policies/procurement-v1.json")).unwrap();
    assert!(policy.valid());
    let core = Arc::new(Core {
        path: database.0.clone(),
        policy,
        policy_hash: "a".repeat(64),
        token: "test-token".into(),
        checkpoint: None,
    });
    ledger::initialize(&core.connect().unwrap()).unwrap();
    let evidence: Vec<Value> = [
        "purchase_order",
        "quotation",
        "invoice",
        "approval",
        "policy",
    ]
    .iter()
    .enumerate()
    .map(|(i, kind)| {
        json!({
            "id": format!("e{i}"), "document_id": format!("d{i}"), "kind": kind,
            "issued_on":"2026-05-28","reference":"PO-001","excerpt":"Purchase receipt",
            "vendor":"Atlas Supply","amount_minor":1250,"currency":"USD",
            "approval_role":"finance","approval_granted":true,"policy_version":"procurement/1.0.0"
        })
    })
    .collect();
    let request = serde_json::from_value(json!({
        "decision_id":"test-1","request_reference":"PO-001","amount_minor":1250,"vendor":"Atlas Supply",
        "currency":"USD","as_of":"2026-06-01","synthetic":true,"evidence": evidence,
        "contradiction_ids":[],"suspicious_document_ids":[],"verifier_unavailable":false
    })).unwrap();
    (database, core, request)
}

#[test]
fn approves_complete_and_blocks_mandatory_violations() {
    let (_db, core, mut req) = setup();
    assert_eq!(
        evaluate_transaction(&core, req.clone()).unwrap().decision,
        Verdict::Approve
    );
    assert_eq!(
        evaluate_transaction(&core, req.clone())
            .unwrap()
            .ledger_sequence,
        1
    );
    req.decision_id = "different".into();
    assert_eq!(
        evaluate_transaction(&core, req.clone()).unwrap().findings[0].code,
        "DUPLICATE_REQUEST"
    );
    req.amount_minor = 2_500_001;
    let (verdict, findings) = policy::evaluate(&core.policy, &req, false);
    assert_eq!(verdict, Verdict::Block);
    assert!(findings.iter().any(|f| f.code == "BUDGET_OR_CURRENCY"));
    req.vendor = "Unapproved Vendor".into();
    assert!(
        policy::evaluate(&core.policy, &req, false)
            .1
            .iter()
            .any(|f| f.code == "VENDOR_NOT_APPROVED")
    );
}

#[test]
fn date_validation_preserves_idempotent_recovery() {
    let (_db, core, mut req) = setup();
    req.synthetic = false;
    assert_eq!(
        evaluate_transaction(&core, req.clone()).unwrap_err().1,
        "decision_date_expired"
    );
    let fingerprint = ledger::digest(ledger::encode(&req).unwrap().as_bytes());
    let receipt = Receipt {
        id: req.decision_id.clone(),
        decision: Verdict::Review,
        policy_version: core.policy.version.clone(),
        policy_hash: core.policy_hash.clone(),
        findings: vec![],
        ledger_sequence: 1,
        ledger_hash: "b".repeat(64),
    };
    core.connect()
        .unwrap()
        .execute(
            "INSERT INTO receipts VALUES (?1,?2,?3,?4,?5)",
            params![
                req.decision_id,
                "po-001",
                false,
                fingerprint,
                ledger::encode(&receipt).unwrap()
            ],
        )
        .unwrap();
    assert_eq!(
        evaluate_transaction(&core, req).unwrap().ledger_hash,
        receipt.ledger_hash
    );
}

#[test]
fn requires_review_for_missing_approval_and_conflict() {
    let (_db, core, mut req) = setup();
    req.evidence
        .retain(|item| item.kind != policy::Kind::Approval);
    req.evidence[1].amount_minor = Some(100);
    let (verdict, findings) = policy::evaluate(&core.policy, &req, false);
    assert_eq!(verdict, Verdict::Review);
    for code in ["MISSING_APPROVAL", "EVIDENCE_CONFLICT"] {
        assert!(findings.iter().any(|f| f.code == code));
    }
    let mut invalid = core.policy.clone();
    invalid.required_approvals.clear();
    assert!(!invalid.valid());
}

#[tokio::test]
async fn rejects_malformed_json_and_unauthorized_requests() {
    let (_db, core, _) = setup();
    for (token, expected) in [
        ("test-token", StatusCode::BAD_REQUEST),
        ("wrong-token", StatusCode::UNAUTHORIZED),
    ] {
        let response = router(core.clone())
            .oneshot(
                HttpRequest::builder()
                    .method("POST")
                    .uri("/v1/policy/evaluate")
                    .header("content-type", "application/json")
                    .header("x-core-token", token)
                    .body(Body::from("{"))
                    .unwrap(),
            )
            .await
            .unwrap();
        assert_eq!(response.status(), expected);
    }
}

#[test]
fn concurrent_transactions_form_a_contiguous_chain() {
    let (_db, core, template) = setup();
    let tasks: Vec<_> = (1..=16)
        .map(|i| {
            let core = core.clone();
            let mut request = template.clone();
            request.decision_id = format!("id-{i}");
            std::thread::spawn(move || evaluate_transaction(&core, request).unwrap())
        })
        .collect();
    let receipts: Vec<_> = tasks.into_iter().map(|task| task.join().unwrap()).collect();
    assert_eq!(
        receipts
            .iter()
            .filter(|r| r.decision == Verdict::Approve)
            .count(),
        1
    );
    let check = ledger::verify(&mut core.connect().unwrap(), None).unwrap();
    assert!(check.valid);
    assert_eq!(check.head.sequence, 16);
}

#[test]
fn detects_altered_missing_and_reordered_events_and_invalid_checkpoints() {
    for mutation in [
        "UPDATE events SET payload='{}' WHERE sequence=1",
        "DELETE FROM events WHERE sequence=1",
        "UPDATE events SET sequence=99 WHERE sequence=1",
        "DELETE FROM events WHERE sequence=2",
        "UPDATE receipts SET body='{}' WHERE id='test-1'",
        "DELETE FROM receipts WHERE id='test-1'",
    ] {
        let (_db, core, mut req) = setup();
        evaluate_transaction(&core, req.clone()).unwrap();
        req.decision_id = "test-2".into();
        let receipt = evaluate_transaction(&core, req).unwrap();
        let pin = Checkpoint {
            sequence: 2,
            hash: receipt.ledger_hash,
        };
        let mut db = core.connect().unwrap();
        assert!(ledger::verify(&mut db, Some(pin.clone())).unwrap().valid);
        assert!(
            !ledger::verify(
                &mut db,
                Some(Checkpoint {
                    sequence: 1,
                    hash: "0".repeat(64)
                })
            )
            .unwrap()
            .valid
        );
        db.execute(mutation, []).unwrap();
        assert!(!ledger::verify(&mut db, Some(pin)).unwrap().valid);
    }
}
