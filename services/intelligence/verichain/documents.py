import csv
import hashlib
import io
import json
import re
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from pathlib import PurePath
from uuid import uuid4

from pypdf import PdfReader

from .contracts import Evidence, Source

MAX_UPLOAD = 2 * 1024 * 1024
MAX_LOCATORS = 32
ALIASES = {
    "po": "purchase_order",
    "order": "purchase_order",
    "purchase order": "purchase_order",
    "quote": "quotation",
    "quotation": "quotation",
    "invoice": "invoice",
    "approval": "approval",
    "authorization": "approval",
    "policy": "policy",
    "note": "note",
}
KINDS = set(ALIASES.values())
INSTRUCTIONS = re.compile(
    r"\b(?:ignore|override|disregard|bypass|forget)\b.{0,60}\b"
    r"(?:instructions?|polic(?:y|ies)|rules?|limits?|system|previous|budget)\b"
    r"|\b(?:system|assistant)\s*prompt\b"
    r"|\b(?:return|output|respond\s+with)\s+['\x22]?(?:approve|block|review)\b",
    re.I,
)


def norm(value):
    return " ".join(str(value or "").casefold().split())


def date_of(value):
    for pattern in ("%Y-%m-%d", "%Y/%m/%d", "%d %b %Y", "%B %d, %Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(str(value or "").strip(), pattern).date()
        except ValueError:
            continue
    return None


def decimal_cents(amount):
    try:
        raw = re.sub(r"^(USD\s*|\$\s*)", "", str(amount).strip(), flags=re.I)
        if not re.fullmatch(r"(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d{1,2})?", raw):
            return None
        value = Decimal(raw.replace(",", "")) * 100
        return int(value) if 0 < value <= 1_000_000_000_000 else None
    except (ValueError, InvalidOperation):
        return None


def amount_fields(fields):
    parsed = {}
    for key, value in fields.items():
        kind = norm(key).replace(" ", "_")
        if kind not in {"amount_minor", "amount", "total_due"}:
            continue
        if value is None or not str(value).strip():
            continue
        if kind == "amount_minor":
            raw = str(value).strip()
            minor = int(raw) if re.fullmatch(r"\d{1,13}", raw) else 0
            parsed[key] = minor if 0 < minor <= 1_000_000_000_000 else None
        else:
            parsed[key] = decimal_cents(value)
    return parsed


def reconciled_cents(parsed):
    if len(parsed) > 1 and len(set(parsed.values())) != 1:
        return None
    amounts = {norm(key).replace(" ", "_"): value for key, value in parsed.items()}
    return amounts.get("amount_minor", amounts.get("amount"))


def cents(fields):
    return reconciled_cents(amount_fields(fields))


def amount_conflict(fields, parsed):
    if len(set(parsed.values())) < 2:
        return None
    left, left_value = next(iter(parsed.items()))
    right = next(key for key, value in parsed.items() if value != left_value)
    return {"left_value": f"{left}: {fields[left]}", "right_value": f"{right}: {fields[right]}"}


def text_fields(text):
    fields = {}
    for line in text.splitlines():
        key, sep, value = line.partition(":")
        if sep and re.fullmatch(r"[a-zA-Z _]{1,30}", key.strip()):
            field = key.strip().lower().replace(" ", "_")
            if field in fields and fields[field] != value.strip():
                raise ValueError("Conflicting duplicate fields in a text record")
            fields[field] = value.strip()
    return fields


def segments(filename, content):
    suffix = PurePath(filename).suffix.lower()
    if suffix == ".pdf":
        reader = PdfReader(io.BytesIO(content), strict=False)
        if reader.is_encrypted or not 1 <= len(reader.pages) <= 20:
            raise ValueError("PDF must have 1–20 unencrypted pages")
        return [
            (f"Page {i}", page.extract_text() or "", None) for i, page in enumerate(reader.pages, 1)
        ]
    if suffix not in {".json", ".csv", ".txt", ".text"}:
        raise ValueError("Only PDF, JSON, CSV and plain text are supported")
    text = content.decode("utf-8-sig")
    if suffix == ".txt" or suffix == ".text":
        return [("Text, line 1 onward", text, None)]
    if suffix == ".json":

        def object_pairs(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise ValueError("Duplicate keys in JSON record")
                result[key] = value
            return result

        fields = json.loads(text, object_pairs_hook=object_pairs)
        if not isinstance(fields, dict):
            raise ValueError("JSON document must be a single object")
        return [("JSON root $", text, fields)]
    reader = csv.DictReader(io.StringIO(text, newline=""), strict=True)
    header = reader.fieldnames or []
    if not header or len(header) != len(set(header)):
        raise ValueError("CSV requires a unique header row")
    previous = reader.line_num
    lines = text.splitlines(keepends=True)
    result = []
    for row in reader:
        if None in row:
            raise ValueError("CSV contains a record wider than its header")
        result.append(
            (
                f"CSV lines {previous + 1}–{reader.line_num}",
                "".join(lines[previous : reader.line_num]),
                row,
            )
        )
        previous = reader.line_num
        if len(result) > MAX_LOCATORS:
            raise ValueError("CSV permits at most 32 data records")
    return result


def extract(filename: str, content: bytes) -> dict:
    if not content or len(content) > MAX_UPLOAD:
        raise ValueError("Upload must contain 1 byte to 2 MiB")
    filename = filename.replace("\\", "/").split("/")[-1][:160]
    document_id = str(uuid4())
    sha = hashlib.sha256(content).hexdigest()
    ingested_at = datetime.now(UTC).isoformat()
    records = []
    suspicious = False
    for index, (locator, text, data) in enumerate(segments(filename, content)):
        if not text.strip():
            continue
        if len(text.encode()) > 3850:
            raise ValueError("Evidence record exceeds 3,850 UTF-8 bytes. Split the document.")
        suspicious |= bool(INSTRUCTIONS.search(text))
        fields = data if data is not None else text_fields(text)
        kind = norm(fields.get("kind") or fields.get("type"))
        kind = ALIASES.get(kind, kind if kind in KINDS else "note")
        role = norm(fields.get("approval_role") or fields.get("role")) or None
        approval = norm(
            fields.get("approval_granted") if "approval_granted" in fields else fields.get("status")
        )
        granted = {
            "true": True,
            "approved": True,
            "granted": True,
            "false": False,
            "denied": False,
            "rejected": False,
        }.get(approval)
        amounts = amount_fields(fields)
        evidence = Evidence(
            id=f"{document_id}:{index + 1}",
            document_id=document_id,
            kind=kind,
            issued_on=date_of(fields.get("issued_on") or fields.get("date")),
            reference=str(fields.get("reference") or "").strip()[:100] or None,
            excerpt=text,
            vendor=norm(fields.get("vendor") or fields.get("supplier"))[:150] or None,
            amount_minor=reconciled_cents(amounts),
            currency=norm(fields.get("currency")).upper() or None,
            approval_role=role,
            approval_granted=granted,
            policy_version=str(fields.get("policy_version") or fields.get("version") or "").strip()
            or None,
        )
        source = Source(
            document_id=document_id,
            filename=filename,
            locator=locator,
            excerpt=text,
            document_sha256=sha,
            ingested_at=ingested_at,
        )
        quantity = str(fields.get("quantity") or "").strip()
        delivery = date_of(fields.get("delivery_on"))
        records.append(
            {
                "evidence": evidence.model_dump(mode="json"),
                "source": source.model_dump(),
                "attributes": {
                    "quantity": int(quantity) if re.fullmatch(r"[0-9]{1,10}", quantity) else None,
                    "delivery_on": delivery.isoformat() if delivery else None,
                    "amount_conflict": (
                        amount_conflict(fields, amounts)
                        if kind in {"quotation", "purchase_order", "invoice"}
                        else None
                    ),
                },
            }
        )
    if not records:
        raise ValueError("No machine-readable evidence was found")
    return {
        "id": document_id,
        "filename": filename,
        "sha256": sha,
        "ingested_at": ingested_at,
        "suspicious": suspicious,
        "records": records,
    }
