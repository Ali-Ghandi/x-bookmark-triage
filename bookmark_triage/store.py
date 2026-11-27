"""Local token and read-state files. Never commit the data directory."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(path, 0o700)
    except OSError:
        pass
    return path


def _load(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    return data if isinstance(data, dict) else {}


def _save(path: Path, data: dict[str, Any]) -> None:
    ensure_dir(path.parent)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    tmp.replace(path)


def token_path(data_dir: Path) -> Path:
    return data_dir / "token.json"


def read_state_path(data_dir: Path) -> Path:
    return data_dir / "read-state.json"


def load_token(data_dir: Path) -> dict[str, Any]:
    return _load(token_path(data_dir))


def save_token(data_dir: Path, token: dict[str, Any]) -> None:
    # Keep a previous refresh token if a rotate response omits it.
    existing = load_token(data_dir)
    if not token.get("refresh_token") and existing.get("refresh_token"):
        token = dict(token)
        token["refresh_token"] = existing["refresh_token"]
    _save(token_path(data_dir), token)


def clear_token(data_dir: Path) -> None:
    path = token_path(data_dir)
    if path.exists():
        path.unlink()


def load_read_ids(data_dir: Path) -> set[str]:
    data = _load(read_state_path(data_dir))
    ids = data.get("read_ids") or []
    return {str(i) for i in ids}


def save_read_ids(data_dir: Path, ids: set[str]) -> None:
    _save(read_state_path(data_dir), {"read_ids": sorted(ids)})
