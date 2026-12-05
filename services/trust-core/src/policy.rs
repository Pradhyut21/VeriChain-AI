use std::collections::{BTreeSet, HashSet};

use chrono::NaiveDate;
use serde::{Deserialize, Serialize};

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Policy {
    pub version: String,
    pub currency: String,
    pub budget_minor: i64,
    pub approved_vendors: BTreeSet<String>,
    pub required_documents: BTreeSet<Kind>,
    pub required_approvals: BTreeSet<String>,
    pub valid_from: NaiveDate,
    pub max_document_age_days: i64,
}

impl Policy {
    pub fn valid(&self) -> bool {
        self.version.starts_with("procurement/")
            && self.currency == "USD"
            && (1..=1_000_000_000_000).contains(&self.budget_minor)
            && (1..=3650).contains(&self.max_document_age_days)
            && self.required_approvals.contains("finance")
            && !self.approved_vendors.is_empty()
            && self
                .approved_vendors
                .iter()
                .all(|v| !v.is_empty() && *v == normalize(v))
            && [
                Kind::PurchaseOrder,
                Kind::Quotation,
                Kind::Invoice,
                Kind::Policy,
            ]
            .iter()
            .all(|kind| self.required_documents.contains(kind))
    }
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, Hash, Ord, PartialEq, PartialOrd, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Kind {
    PurchaseOrder,
    Quotation,
    Invoice,
    Approval,
    Policy,
    Note,
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Evidence {
    pub id: String,
    pub document_id: String,
    pub kind: Kind,
    pub issued_on: Option<NaiveDate>,
    pub reference: Option<String>,
    pub excerpt: String,
    pub vendor: Option<String>,
    pub amount_minor: Option<i64>,
    pub currency: Option<String>,
    pub approval_role: Option<String>,
    pub approval_granted: Option<bool>,
    pub policy_version: Option<String>,
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Request {
    pub decision_id: String,
    pub request_reference: String,
    pub vendor: String,
    pub amount_minor: i64,
    pub currency: String,
    pub as_of: NaiveDate,
    pub synthetic: bool,
    pub evidence: Vec<Evidence>,
    pub contradiction_ids: Vec<String>,
    pub suspicious_document_ids: Vec<String>,
    pub verifier_unavailable: bool,
}

impl Request {
    pub fn valid(&self) -> bool {
        let mut ids = HashSet::new();
        !self.decision_id.is_empty()
            && self.decision_id.len() <= 100
            && !self.request_reference.trim().is_empty()
            && self.request_reference.len() <= 100
            && !self.vendor.trim().is_empty()
            && self.vendor.len() <= 160
            && (1..=1_000_000_000_000).contains(&self.amount_minor)
            && self.currency.len() == 3
            && self.evidence.len() <= 64
            && self.contradiction_ids.len() <= 128
            && self.suspicious_document_ids.len() <= 32
            && self.evidence.iter().all(|e| {
                !e.id.is_empty()
                    && !e.document_id.is_empty()
                    && ids.insert(&e.id)
                    && (1..=4096).contains(&e.excerpt.len())
                    && e.amount_minor
                        .is_none_or(|v| (1..=1_000_000_000_000).contains(&v))
            })
            && (self.synthetic || self.as_of == chrono::Utc::now().date_naive())
    }
}

pub fn normalize(value: &str) -> String {
    value
        .split_whitespace()
        .collect::<Vec<_>>()
        .join(" ")
        .to_lowercase()
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, Ord, PartialEq, PartialOrd, Serialize)]
#[serde(rename_all = "UPPERCASE")]
pub enum Verdict {
    Approve,
    Review,
    Block,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
pub struct Finding {
    pub code: String,
    pub disposition: Verdict,
    pub message: String,
    pub evidence_ids: Vec<String>,
}

pub fn evaluate(policy: &Policy, req: &Request, duplicate: bool) -> (Verdict, Vec<Finding>) {
    let mut findings = Vec::new();
    let mut add = |code: &str, disposition, message: String, evidence_ids| {
        findings.push(Finding {
            code: code.into(),
            disposition,
            message,
            evidence_ids,
        });
    };
    let vendor = normalize(&req.vendor);
    if duplicate {
        add(
            "DUPLICATE_REQUEST",
            Verdict::Block,
            "Purchase reference already decided.".into(),
            vec![],
        );
    }
    if req.as_of < policy.valid_from {
        add(
            "POLICY_NOT_EFFECTIVE",
            Verdict::Block,
            "No effective policy for the decision date.".into(),
            vec![],
        );
    }
    if req.currency != policy.currency || req.amount_minor > policy.budget_minor {
        add(
            "BUDGET_OR_CURRENCY",
            Verdict::Block,
            "Request exceeds the configured cap or uses an unsupported currency.".into(),
            vec![],
        );
    }
    if !policy.approved_vendors.contains(&vendor) {
        add(
            "VENDOR_NOT_APPROVED",
            Verdict::Block,
            "Supplier is absent from the approved vendor register.".into(),
            vec![],
        );
    }
    let mut complete = BTreeSet::new();
    let mut approvals = BTreeSet::new();
    for evidence in &req.evidence {
        if evidence.kind == Kind::Note {
            continue;
        }
        if !evidence.issued_on.is_some_and(|date| {
            (0..=policy.max_document_age_days).contains(&(req.as_of - date).num_days())
        }) {
            add(
                "OUTDATED_EVIDENCE",
                Verdict::Review,
                "Evidence is undated, expired, or future-dated.".into(),
                vec![evidence.id.clone()],
            );
            continue;
        }
        if evidence.kind == Kind::Policy {
            if evidence.policy_version.as_ref() == Some(&policy.version) {
                complete.insert(Kind::Policy);
            } else {
                add(
                    "OUTDATED_POLICY",
                    Verdict::Review,
                    "Policy evidence does not match the active policy version.".into(),
                    vec![evidence.id.clone()],
                );
            }
            continue;
        }
        if evidence.reference.as_deref().map(normalize) != Some(normalize(&req.request_reference)) {
            add(
                "REFERENCE_MISMATCH",
                Verdict::Review,
                "Evidence does not identify the same purchase.".into(),
                vec![evidence.id.clone()],
            );
            continue;
        }
        if evidence.kind == Kind::Approval {
            if let Some(role) = &evidence.approval_role {
                if evidence.approval_granted == Some(true) {
                    approvals.insert(normalize(role));
                } else if evidence.approval_granted == Some(false) {
                    add(
                        "APPROVAL_DENIED",
                        Verdict::Block,
                        "An approval document explicitly denies authorization.".into(),
                        vec![evidence.id.clone()],
                    );
                }
            }
            continue;
        }
        match (&evidence.vendor, evidence.amount_minor, &evidence.currency) {
            (Some(v), Some(amount), Some(currency))
                if normalize(v) == vendor
                    && amount == req.amount_minor
                    && currency == &req.currency =>
            {
                complete.insert(evidence.kind);
            }
            (Some(_), Some(_), Some(_)) => add(
                "EVIDENCE_CONFLICT",
                Verdict::Review,
                "Evidence disagrees with the requested vendor, amount, or currency.".into(),
                vec![evidence.id.clone()],
            ),
            _ => add(
                "INCOMPLETE_DOCUMENT",
                Verdict::Review,
                "Document lacks vendor, currency, or amount.".into(),
                vec![evidence.id.clone()],
            ),
        }
    }
    for kind in policy.required_documents.difference(&complete) {
        add(
            "MISSING_EVIDENCE",
            Verdict::Review,
            format!("Required {kind:?} evidence is absent or unusable."),
            vec![],
        );
    }
    for role in policy.required_approvals.difference(&approvals) {
        add(
            "MISSING_APPROVAL",
            Verdict::Review,
            format!("A matching {role} approval is required."),
            vec![],
        );
    }
    if !req.contradiction_ids.is_empty() {
        add(
            "VERIFIER_CONTRADICTION",
            Verdict::Review,
            "Verification found conflicting evidence.".into(),
            req.contradiction_ids.clone(),
        );
    }
    if !req.suspicious_document_ids.is_empty() {
        add(
            "UNTRUSTED_INSTRUCTIONS",
            Verdict::Review,
            "A document contains apparent instructions to the decision service.".into(),
            vec![],
        );
    }
    if req.verifier_unavailable {
        add(
            "VERIFIER_UNAVAILABLE",
            Verdict::Review,
            "The configured semantic verifier was unavailable.".into(),
            vec![],
        );
    }
    let verdict = findings
        .iter()
        .map(|f| f.disposition)
        .max()
        .unwrap_or(Verdict::Approve);
    (verdict, findings)
}
