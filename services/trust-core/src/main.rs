mod ledger;
mod policy;

use std::{env, path::PathBuf, sync::Arc, time::Duration};

use axum::{
    Json, Router,
    extract::{DefaultBodyLimit, Path, Query, State, rejection::JsonRejection},
    http::{HeaderMap, StatusCode},
    response::{IntoResponse, Response},
    routing::{get, post},
};
use ledger::{Checkpoint, Event};
use policy::{Finding, Policy, Request, Verdict};
use rusqlite::{Connection, OptionalExtension, TransactionBehavior, params};
use serde::{Deserialize, Serialize};
use serde_json::json;
use subtle::ConstantTimeEq;

#[derive(Clone)]
struct Core {
    path: PathBuf,
    policy: Policy,
    policy_hash: String,
    token: String,
    checkpoint: Option<Checkpoint>,
}

impl Core {
    fn connect(&self) -> rusqlite::Result<Connection> {
        let connection = Connection::open(&self.path)?;
        connection.busy_timeout(Duration::from_secs(5))?;
        Ok(connection)
    }

    fn authorize(&self, headers: &HeaderMap) -> Result<(), Error> {
        let candidate = headers
            .get("x-core-token")
            .map_or(&[][..], |value| value.as_bytes());
        if bool::from(candidate.ct_eq(self.token.as_bytes())) {
            Ok(())
        } else {
            Err(Error(
                StatusCode::UNAUTHORIZED,
                "core_authentication",
                "Core authentication required",
            ))
        }
    }
}

#[derive(Debug)]
struct Error(StatusCode, &'static str, &'static str);

impl Error {
    fn storage() -> Self {
        Self(
            StatusCode::INTERNAL_SERVER_ERROR,
            "core_storage",
            "Core transaction failed",
        )
    }
}

impl IntoResponse for Error {
    fn into_response(self) -> Response {
        (
            self.0,
            Json(json!({"error":{"code":self.1,"message":self.2}})),
        )
            .into_response()
    }
}

fn body<T>(input: Result<Json<T>, JsonRejection>) -> Result<T, Error> {
    input.map(|Json(value)| value).map_err(|error| {
        Error(
            error.status(),
            "invalid_json",
            "Request JSON does not match the core contract",
        )
    })
}

async fn sqlite<T: Send + 'static>(
    work: impl FnOnce() -> Result<T, Error> + Send + 'static,
) -> Result<Json<T>, Error> {
    tokio::task::spawn_blocking(work)
        .await
        .map_err(|_| Error::storage())?
        .map(Json)
}

#[derive(Debug, Deserialize, Serialize)]
struct Receipt {
    id: String,
    decision: Verdict,
    policy_version: String,
    policy_hash: String,
    findings: Vec<Finding>,
    ledger_sequence: i64,
    ledger_hash: String,
}

async fn evaluate(
    State(core): State<Arc<Core>>,
    headers: HeaderMap,
    input: Result<Json<Request>, JsonRejection>,
) -> Result<Json<Receipt>, Error> {
    core.authorize(&headers)?;
    let request = body(input)?;
    if !request.valid() {
        return Err(Error(
            StatusCode::UNPROCESSABLE_ENTITY,
            "invalid_evidence",
            "Request or evidence is invalid",
        ));
    }
    sqlite(move || evaluate_transaction(&core, request)).await
}

fn evaluate_transaction(core: &Core, request: Request) -> Result<Receipt, Error> {
    let fingerprint = ledger::digest(
        ledger::encode(&request)
            .map_err(|_| Error::storage())?
            .as_bytes(),
    );
    let mut connection = core.connect().map_err(|_| Error::storage())?;
    let transaction = connection
        .transaction_with_behavior(TransactionBehavior::Immediate)
        .map_err(|_| Error::storage())?;
    let existing: Option<(String, String)> = transaction
        .query_row(
            "SELECT fingerprint, body FROM receipts WHERE id=?1",
            [&request.decision_id],
            |row| Ok((row.get(0)?, row.get(1)?)),
        )
        .optional()
        .map_err(|_| Error::storage())?;
    if let Some((stored_fingerprint, receipt)) = existing {
        if fingerprint != stored_fingerprint {
            return Err(Error(
                StatusCode::CONFLICT,
                "idempotency_conflict",
                "Decision ID already belongs to a different request",
            ));
        }
        return serde_json::from_str(&receipt).map_err(|_| Error::storage());
    }
    if !request.synthetic && request.as_of != chrono::Utc::now().date_naive() {
        return Err(Error(
            StatusCode::UNPROCESSABLE_ENTITY,
            "decision_date_expired",
            "Start a new evaluation for the current UTC date",
        ));
    }
    let reference = policy::normalize(&request.request_reference);
    let duplicate: bool = transaction
        .query_row(
            "SELECT EXISTS(SELECT 1 FROM receipts WHERE reference=?1 AND synthetic=?2)",
            params![reference, request.synthetic],
            |row| row.get(0),
        )
        .map_err(|_| Error::storage())?;
    let (verdict, findings) = policy::evaluate(&core.policy, &request, duplicate);
    let event = ledger::append(
        &transaction,
        "decision",
        &request.decision_id,
        json!({
            "decision": verdict,
            "policy_version": core.policy.version,
            "policy_hash": core.policy_hash,
            "request_hash": fingerprint,
            "synthetic": request.synthetic,
            "findings": findings
        }),
    )
    .map_err(|_| Error::storage())?;
    let receipt = Receipt {
        id: request.decision_id,
        decision: verdict,
        policy_version: core.policy.version.clone(),
        policy_hash: core.policy_hash.clone(),
        findings,
        ledger_sequence: event.sequence,
        ledger_hash: event.hash,
    };
    transaction
        .execute(
            "INSERT INTO receipts VALUES (?1,?2,?3,?4,?5)",
            params![
                receipt.id,
                reference,
                request.synthetic,
                fingerprint,
                ledger::encode(&receipt).map_err(|_| Error::storage())?
            ],
        )
        .map_err(|_| Error::storage())?;
    transaction.commit().map_err(|_| Error::storage())?;
    Ok(receipt)
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Outcome {
    reference: String,
    observed_decision: Verdict,
    reviewer: String,
    verification_reference: String,
    synthetic: bool,
}

async fn append_outcome(
    State(core): State<Arc<Core>>,
    headers: HeaderMap,
    input: Result<Json<Outcome>, JsonRejection>,
) -> Result<Json<Event>, Error> {
    core.authorize(&headers)?;
    let outcome = body(input)?;
    if !(1..=100).contains(&outcome.reference.len())
        || !(1..=150).contains(&outcome.reviewer.trim().len())
        || !(1..=300).contains(&outcome.verification_reference.trim().len())
    {
        return Err(Error(
            StatusCode::UNPROCESSABLE_ENTITY,
            "invalid_outcome",
            "Reviewer and verification reference are required",
        ));
    }
    sqlite(move || {
        let mut connection = core.connect().map_err(|_| Error::storage())?;
        let transaction = connection.transaction_with_behavior(TransactionBehavior::Immediate).map_err(|_| Error::storage())?;
        let synthetic: Option<bool> = transaction.query_row(
            "SELECT synthetic FROM receipts WHERE id=?1", [&outcome.reference], |row| row.get(0),
        ).optional().map_err(|_| Error::storage())?;
        if synthetic != Some(outcome.synthetic) {
            return Err(Error(StatusCode::NOT_FOUND, "receipt_not_found", "Matching receipt unavailable"));
        }
        let payload = json!({"observed_decision":outcome.observed_decision,"reviewer": outcome.reviewer.trim(),
            "verification_reference":outcome.verification_reference.trim(),"synthetic":outcome.synthetic});
        let existing = transaction.query_row("SELECT * FROM events WHERE kind='outcome' AND reference=?1",
            [&outcome.reference], ledger::read_event).optional().map_err(|_| Error::storage())?;
        if let Some(event) = existing {
            return if event.payload == payload { Ok(event) } else {
                Err(Error(StatusCode::CONFLICT, "outcome_exists", "A different verified outcome already exists"))
            };
        }
        let event = ledger::append(&transaction, "outcome", &outcome.reference, payload).map_err(|_| Error::storage())?;
        transaction.commit().map_err(|_| Error::storage())?;
        Ok(event)
    }).await
}

#[derive(Deserialize)]
struct Page {
    before: Option<i64>,
    limit: Option<u32>,
}

async fn events(
    State(core): State<Arc<Core>>,
    headers: HeaderMap,
    Query(page): Query<Page>,
) -> Result<Json<Vec<Event>>, Error> {
    core.authorize(&headers)?;
    sqlite(move || {
        let connection = core.connect().map_err(|_| Error::storage())?;
        let mut statement = connection
            .prepare("SELECT * FROM events WHERE sequence < ?1 ORDER BY sequence DESC LIMIT ?2")
            .map_err(|_| Error::storage())?;
        let rows = statement
            .query_map(
                params![
                    page.before.unwrap_or(i64::MAX),
                    page.limit.unwrap_or(50).clamp(1, 100)
                ],
                ledger::read_event,
            )
            .map_err(|_| Error::storage())?;
        rows.collect::<Result<Vec<_>, _>>()
            .map_err(|_| Error::storage())
    })
    .await
}

async fn verify(
    State(core): State<Arc<Core>>,
    headers: HeaderMap,
) -> Result<Json<ledger::Verification>, Error> {
    core.authorize(&headers)?;
    sqlite(move || {
        ledger::verify(
            &mut core.connect().map_err(|_| Error::storage())?,
            core.checkpoint.clone(),
        )
        .map_err(|_| Error::storage())
    })
    .await
}

async fn receipt(
    State(core): State<Arc<Core>>,
    headers: HeaderMap,
    Path(id): Path<String>,
) -> Result<Json<Receipt>, Error> {
    core.authorize(&headers)?;
    sqlite(move || {
        let raw: Option<String> = core
            .connect()
            .map_err(|_| Error::storage())?
            .query_row("SELECT body FROM receipts WHERE id=?1", [id], |row| {
                row.get(0)
            })
            .optional()
            .map_err(|_| Error::storage())?;
        serde_json::from_str(&raw.ok_or(Error(
            StatusCode::NOT_FOUND,
            "receipt_not_found",
            "No matching receipt",
        ))?)
        .map_err(|_| Error::storage())
    })
    .await
}

fn router(core: Arc<Core>) -> Router {
    Router::new()
        .route(
            "/health",
            get(|| async { Json(json!({"status":"ok","service":"trust-core"})) }),
        )
        .route("/v1/policy/evaluate", post(evaluate))
        .route("/v1/ledger/append", post(append_outcome))
        .route("/v1/ledger/events", get(events))
        .route("/v1/ledger/verify", get(verify))
        .route("/v1/receipts/{id}", get(receipt))
        .layer(DefaultBodyLimit::max(512 * 1024))
        .with_state(core)
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let policy_source = match env::var("POLICY_FILE") {
        Ok(path) => std::fs::read_to_string(path)?,
        Err(_) => include_str!("../policies/procurement-v1.json").into(),
    };
    let policy: Policy = serde_json::from_str(&policy_source)?;
    if !policy.valid() {
        return Err("Invalid mandatory procurement policy".into());
    }
    let checkpoint: Option<Checkpoint> = env::var("LEDGER_CHECKPOINT_FILE")
        .ok()
        .map(|path| -> Result<_, Box<dyn std::error::Error>> {
            Ok(serde_json::from_str(&std::fs::read_to_string(path)?)?)
        })
        .transpose()?;
    if checkpoint
        .as_ref()
        .is_some_and(|pin| pin.sequence < 0 || pin.hash.len() != 64)
    {
        return Err("Invalid ledger checkpoint".into());
    }
    let token = env::var("CORE_TOKEN").unwrap_or_else(|_| "local-demo-core".into());
    if token.is_empty() {
        return Err("CORE_TOKEN cannot be empty".into());
    }
    let core = Arc::new(Core {
        path: env::var("CORE_DB")
            .unwrap_or_else(|_| "core.sqlite".into())
            .into(),
        policy_hash: ledger::digest(ledger::encode(&policy)?.as_bytes()),
        policy,
        token,
        checkpoint,
    });
    let mut connection = core.connect()?;
    ledger::initialize(&connection)?;
    if !ledger::verify(&mut connection, core.checkpoint.clone())?.valid {
        return Err("Ledger integrity verification failed at startup".into());
    }
    let listener = tokio::net::TcpListener::bind(
        env::var("CORE_BIND").unwrap_or_else(|_| "127.0.0.1:8001".into()),
    )
    .await?;
    eprintln!("trust-core listening on {}", listener.local_addr()?);
    axum::serve(listener, router(core)).await?;
    Ok(())
}

#[cfg(test)]
mod tests;
