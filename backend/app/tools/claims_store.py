"""Thread-safe JSON persistence for the mock claims database."""

from __future__ import annotations

import json
import logging
import re
import threading
from pathlib import Path
from typing import Any

from app.config import get_settings

logger = logging.getLogger(__name__)

_LOCK = threading.RLock()
_CLAIM_ID_RE = re.compile(r"^CLM-(\d+)$", re.IGNORECASE)


class ClaimsStoreError(RuntimeError):
    """Raised when the mock claims file cannot be read or written safely."""


def claims_path() -> Path:
    return get_settings().claims_path


def load_claims() -> list[dict[str, Any]]:
    path = claims_path()
    with _LOCK:
        if not path.exists():
            logger.warning("Claims file missing at %s; creating an empty store", path)
            _atomic_write(path, [])
            return []
        try:
            raw = path.read_text(encoding="utf-8")
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ClaimsStoreError("Claims database file is corrupted or not valid JSON.") from exc
        except OSError as exc:
            raise ClaimsStoreError("Unable to read the claims database.") from exc
        if not isinstance(data, list):
            raise ClaimsStoreError("Claims database must be a JSON array.")
        return data


def save_claims(claims: list[dict[str, Any]]) -> None:
    path = claims_path()
    with _LOCK:
        _atomic_write(path, claims)


def find_claim(claim_id: str) -> dict[str, Any] | None:
    target = claim_id.strip().upper()
    for claim in load_claims():
        if str(claim.get("claim_id", "")).strip().upper() == target:
            return claim
    return None


def append_claim(record: dict[str, Any]) -> dict[str, Any]:
    with _LOCK:
        claims = load_claims()
        existing_ids = {str(c.get("claim_id", "")).upper() for c in claims}
        if record["claim_id"].upper() in existing_ids:
            record = {**record, "claim_id": next_claim_id(claims)}
        claims.append(record)
        save_claims(claims)
        return record


def next_claim_id(claims: list[dict[str, Any]] | None = None) -> str:
    rows = claims if claims is not None else load_claims()
    highest = 1000
    for claim in rows:
        match = _CLAIM_ID_RE.match(str(claim.get("claim_id", "")).strip())
        if match:
            highest = max(highest, int(match.group(1)))
    return f"CLM-{highest + 1:04d}"


def _atomic_write(path: Path, payload: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    serialized = json.dumps(payload, indent=2)
    tmp_path.write_text(serialized, encoding="utf-8")
    tmp_path.replace(path)
