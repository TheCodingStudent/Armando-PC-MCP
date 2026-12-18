import json
import os
import hashlib
from pathlib import Path
from uuid import uuid4
from datetime import datetime, timezone
import difflib

BASE_DIR = Path.home() / "Armando-PC-MCP"
WORKSPACE = (BASE_DIR / "workspace").resolve()

PENDING_DIR = BASE_DIR / "pending"
PENDING_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_EXTENSIONS = {".py", ".txt", ".json", ".md"}

AUDIT_FILE = BASE_DIR / "audit.jsonl"


def log_operation(action, change_id, filename, details=None):
    """
    Registra una operacion en formato JSON Lines.
    """

    record = {
        "timestamp": datetime.now(
            timezone.utc
        ).isoformat(),
        "action": action,
        "change_id": change_id,
        "filename": filename,
        "details": details or {}
    }

    with AUDIT_FILE.open(
        "a",
        encoding="utf-8"
    ) as file:

        file.write(
            json.dumps(
                record,
                ensure_ascii=False
            ) + "\n"
        )


def safe_target(filename):
    """
    Valida que el archivo pertenezca al workspace
    y no utilice enlaces simbolicos.
    """

    if not isinstance(filename, str) or not filename.strip():
        raise ValueError("Nombre de archivo invalido")

    requested = Path(filename)

    if requested.is_absolute():
        raise ValueError("No se permiten rutas absolutas")

    if ".." in requested.parts:
        raise ValueError("No se permite navegar fuera del workspace")

    if ".backups" in requested.parts:
        raise ValueError("No se permite modificar respaldos")

    current = WORKSPACE

    for part in requested.parts:
        current = current / part

        if current.is_symlink():
            raise ValueError("No se permiten enlaces simbolicos")

    target = current.resolve()

    if not target.is_relative_to(WORKSPACE):
        raise ValueError("Acceso fuera del workspace")

    if target.suffix.lower() not in ALLOWED_EXTENSIONS:
        raise ValueError("Extension no permitida")

    if not target.is_file():
        raise FileNotFoundError(filename)

    if target.stat().st_size > 1_000_000:
        raise ValueError("Archivo demasiado grande")

    return target


def file_hash(content):
    return hashlib.sha256(
        content.encode("utf-8")
    ).hexdigest()


def propose_change(filename, old_text, new_text):
    target = safe_target(filename)

    if not old_text:
        raise ValueError("El texto original esta vacio")

    original = target.read_text(encoding="utf-8")

    if original.count(old_text) != 1:
        raise ValueError("Se requiere una coincidencia unica")

    updated = original.replace(old_text, new_text, 1)

    if len(updated.encode("utf-8")) > 1_000_000:
        raise ValueError("El resultado supera 1 MB")

    change_id = uuid4().hex

    proposal = {
        "id": change_id,
        "filename": filename,
        "original_hash": file_hash(original),
        "updated_content": updated,
        "created_at": datetime.now(
            timezone.utc
        ).isoformat()
    }

    proposal_path = PENDING_DIR / f"{change_id}.json"

    with proposal_path.open("x", encoding="utf-8") as f:
        json.dump(proposal, f, ensure_ascii=False, indent=2)

    diff = "".join(
        difflib.unified_diff(
            original.splitlines(keepends=True),
            updated.splitlines(keepends=True),
            fromfile="original",
            tofile="propuesto"
        )
    )

    return {
        "success": True,
        "change_id": change_id,
        "filename": filename,
        "diff": diff,
        "status": "pending"
    }