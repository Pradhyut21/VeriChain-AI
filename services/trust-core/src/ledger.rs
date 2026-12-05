use chrono::{SecondsFormat, Utc};
use rusqlite::{Connection, OptionalExtension, TransactionBehavior, params};
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use sha2::{Digest, Sha256};

pub const GENESIS: &str = "0000000000000000000000000000000000000000000000000000000000000000";

pub fn encode(value: &impl Serialize) -> Result<String, serde_json::Error> {
    serde_jcs::to_string(value)
}

pub fn digest(bytes: &[u8]) -> String {
    format!("{:x}", Sha256::digest(bytes))
}

#[derive(Clone, Debug, Deserialize, Serialize)]
pub struct Event {
    pub sequence: i64,
    pub timestamp: String,
    pub previous_hash: String,
    pub hash: String,
    pub kind: String,
    pub reference: String,
    pub payload: Value,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Checkpoint {
    pub sequence: i64,
    pub hash: String,
}

#[derive(Debug, Serialize)]
pub struct Verification {
    pub valid: bool,
    pub head: Checkpoint,
    pub checkpoint: Option<Checkpoint>,
    pub error: Option<String>,
}

pub fn initialize(connection: &Connection) -> rusqlite::Result<()> {
    connection.execute_batch(
        "PRAGMA journal_mode=WAL;
         CREATE TABLE IF NOT EXISTS events (
           sequence INTEGER PRIMARY KEY, timestamp TEXT NOT NULL, previous_hash TEXT NOT NULL,
           hash TEXT NOT NULL, kind TEXT NOT NULL, reference TEXT NOT NULL, payload TEXT NOT NULL,
           UNIQUE(kind, reference)
         );
         CREATE TABLE IF NOT EXISTS receipts (
           id TEXT PRIMARY KEY, reference TEXT NOT NULL, synthetic INTEGER NOT NULL,
           fingerprint TEXT NOT NULL, body TEXT NOT NULL
         );
         CREATE INDEX IF NOT EXISTS receipts_reference ON receipts(synthetic, reference);",
    )
}

fn event_hash(event: &Event) -> Result<String, serde_json::Error> {
    let material = serde_json::json!({
        "sequence": event.sequence,
        "timestamp": event.timestamp,
        "previous_hash": event.previous_hash,
        "kind": event.kind,
        "reference": event.reference,
        "payload": event.payload
    });
    Ok(digest(encode(&material)?.as_bytes()))
}

pub fn append(
    transaction: &rusqlite::Transaction<'_>,
    kind: &str,
    reference: &str,
    payload: Value,
) -> Result<Event, Box<dyn std::error::Error + Send + Sync>> {
    let (sequence, previous_hash) = transaction
        .query_row(
            "SELECT sequence, hash FROM events ORDER BY sequence DESC LIMIT 1",
            [],
            |row| Ok((row.get::<_, i64>(0)?, row.get::<_, String>(1)?)),
        )
        .optional()?
        .unwrap_or((0, GENESIS.into()));
    let mut event = Event {
        sequence: sequence + 1,
        timestamp: Utc::now().to_rfc3339_opts(SecondsFormat::Millis, true),
        previous_hash,
        hash: String::new(),
        kind: kind.into(),
        reference: reference.into(),
        payload,
    };
    event.hash = event_hash(&event)?;
    transaction.execute(
        "INSERT INTO events VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7)",
        params![
            event.sequence,
            event.timestamp,
            event.previous_hash,
            event.hash,
            kind,
            reference,
            encode(&event.payload)?
        ],
    )?;
    Ok(event)
}

pub fn read_event(row: &rusqlite::Row<'_>) -> rusqlite::Result<Event> {
    let raw: String = row.get(6)?;
    Ok(Event {
        sequence: row.get(0)?,
        timestamp: row.get(1)?,
        previous_hash: row.get(2)?,
        hash: row.get(3)?,
        kind: row.get(4)?,
        reference: row.get(5)?,
        payload: serde_json::from_str(&raw).map_err(|error| {
            rusqlite::Error::FromSqlConversionFailure(
                6,
                rusqlite::types::Type::Text,
                Box::new(error),
            )
        })?,
    })
}

fn receipt_matches(
    statement: &mut rusqlite::Statement<'_>,
    event: &Event,
) -> rusqlite::Result<bool> {
    let stored = statement
        .query_row([&event.reference], |row| {
            Ok((
                row.get::<_, String>(0)?,
                row.get::<_, bool>(1)?,
                row.get::<_, String>(2)?,
            ))
        })
        .optional()?;
    let Some((fingerprint, synthetic, body)) = stored else {
        return Ok(false);
    };
    let canonical_receipt = json!({
        "id": event.reference,
        "decision": event.payload["decision"],
        "policy_version": event.payload["policy_version"],
        "policy_hash": event.payload["policy_hash"],
        "findings": event.payload["findings"],
        "ledger_sequence": event.sequence,
        "ledger_hash": event.hash,
    });
    Ok(
        event.payload["request_hash"].as_str() == Some(fingerprint.as_str())
            && event.payload["synthetic"].as_bool() == Some(synthetic)
            && serde_json::from_str::<Value>(&body).is_ok_and(|value| value == canonical_receipt),
    )
}

pub fn verify(
    connection: &mut Connection,
    checkpoint: Option<Checkpoint>,
) -> rusqlite::Result<Verification> {
    let transaction = connection.transaction_with_behavior(TransactionBehavior::Deferred)?;
    let mut statement = transaction.prepare("SELECT * FROM events ORDER BY sequence")?;
    let mut receipts =
        transaction.prepare("SELECT fingerprint, synthetic, body FROM receipts WHERE id=?1")?;
    let rows = statement.query_map([], read_event)?;
    let mut head = Checkpoint {
        sequence: 0,
        hash: GENESIS.into(),
    };
    let mut matched = checkpoint
        .as_ref()
        .is_none_or(|pin| pin.sequence == 0 && pin.hash == GENESIS);
    let mut failure = None;
    let mut checked_receipts = 0_i64;
    for row in rows {
        let Ok(event) = row else {
            failure = Some("Invalid stored event".into());
            break;
        };
        if event.sequence != head.sequence + 1
            || event.previous_hash != head.hash
            || event_hash(&event).ok().as_ref() != Some(&event.hash)
        {
            failure = Some(format!(
                "Hash, ordering, or sequence mismatch at event {}",
                event.sequence
            ));
            break;
        }
        if event.kind == "decision" {
            if !receipt_matches(&mut receipts, &event)? {
                failure = Some(format!(
                    "Decision receipt does not match event {}",
                    event.sequence
                ));
                break;
            }
            checked_receipts += 1;
        }
        head = Checkpoint {
            sequence: event.sequence,
            hash: event.hash,
        };
        if checkpoint
            .as_ref()
            .is_some_and(|pin| pin.sequence == head.sequence && pin.hash == head.hash)
        {
            matched = true;
        }
    }
    if failure.is_none() && !matched {
        failure = Some("Trusted checkpoint is missing or mismatched".into());
    }
    if failure.is_none() {
        let receipt_count: i64 =
            transaction.query_row("SELECT count(*) FROM receipts", [], |row| row.get(0))?;
        if receipt_count != checked_receipts {
            failure = Some("A stored receipt has no matching decision event".into());
        }
    }
    Ok(Verification {
        valid: failure.is_none(),
        head,
        checkpoint,
        error: failure,
    })
}
