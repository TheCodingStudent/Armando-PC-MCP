import json
import hashlib
import difflib
import os
import shutil
import tempfile

from pathlib import Path
from approvals import (
    PENDING_DIR,
    safe_target,
    file_hash,
    log_operation
)

BASE_DIR = Path.home() / "Armando-PC-MCP"
WORKSPACE = BASE_DIR / "workspace"
BACKUP_DIR = WORKSPACE / ".backups"


def approve_change(change_id):
    # Validar identificador
    if len(change_id) != 32 or any(
        c not in "0123456789abcdef" for c in change_id
    ):
        print("Identificador invalido.")
        return

    proposal_path = PENDING_DIR / f"{change_id}.json"

    if not proposal_path.is_file():
        print("Propuesta no encontrada.")
        return

    proposal = json.loads(
        proposal_path.read_text(encoding="utf-8")
    )

    if proposal.get("id") != change_id:
        print("Identificador inconsistente.")
        return

    target = safe_target(proposal["filename"])

    if target.is_symlink():
        print("No se permiten enlaces simbolicos.")
        return

    original = target.read_text(encoding="utf-8")

    # Comprobar que nadie modifico el archivo
    if file_hash(original) != proposal["original_hash"]:
        print("El archivo cambio desde que se creo la propuesta.")
        print("Genera una nueva propuesta.")
        return

    updated = proposal["updated_content"]

    if len(updated.encode("utf-8")) > 1_000_000:
        print("El resultado supera 1 MB.")
        return

    diff = "".join(
        difflib.unified_diff(
            original.splitlines(keepends=True),
            updated.splitlines(keepends=True),
            fromfile="actual",
            tofile="propuesto"
        )
    )

    print("\n=== CAMBIOS PROPUESTOS ===")
    print(diff or "(Sin diferencias)")

    decision = input(
        "\nEscribe APROBAR para aplicar el cambio: "
    ).strip()

    if decision != "APROBAR":

        log_operation(
            action="rejected",
            change_id=change_id,
            filename=proposal["filename"]
        )

        proposal_path.unlink()

        print("Cambio rechazado.")
        print("La propuesta fue eliminada.")

        return

    # Crear respaldo
    from server import create_backup
    backup = create_backup(target)

    # Escritura temporal y reemplazo
    temp_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=target.parent,
            prefix=".armando_",
            suffix=".tmp",
            delete=False
        ) as temp:
            temp.write(updated)
            temp_path = Path(temp.name)

        # Verificar nuevamente antes del reemplazo
        current = target.read_text(encoding="utf-8")

        if file_hash(current) != proposal["original_hash"]:
            print("El archivo cambio durante la aprobacion.")
            print("Operacion cancelada.")
            return

        # Conservar permisos y metadatos relevantes
        shutil.copystat(target, temp_path)

        # Aplicar modificacion
        os.replace(temp_path, target)

        # Registrar aprobacion
        log_operation(
            action="approved",
            change_id=change_id,
            filename=proposal["filename"],
            details={
                "backup": str(backup)
            }
        )

        # Eliminar propuesta procesada
        proposal_path.unlink()

        print("\nCambio aplicado correctamente.")
        print(f"Respaldo: {backup}")

    finally:
        if temp_path and temp_path.exists():
            temp_path.unlink()


def list_pending_changes():
    """Muestra las propuestas pendientes."""

    proposals = []

    for path in PENDING_DIR.glob("*.json"):
        try:
            proposal = json.loads(
                path.read_text(encoding="utf-8")
            )

            if proposal.get("id") != path.stem:
                continue

            proposals.append(proposal)

        except (OSError, ValueError, KeyError):
            continue

    proposals.sort(
        key=lambda p: p.get("created_at", "")
    )

    return proposals


def interactive_menu():
    """Menu para seleccionar propuestas."""

    while True:
        proposals = list_pending_changes()

        print("\n=== ARMANDO PC ASSISTANT ===")
        print(f"Propuestas pendientes: {len(proposals)}")

        for index, proposal in enumerate(proposals, 1):
            print(
                f"[{index}] {proposal['filename']}"
                f" | {proposal['id'][:8]}"
            )

        print("[0] Salir")

        choice = input("\nSelecciona una propuesta: ").strip()

        if choice == "0":
            break

        if not choice.isdigit():
            print("Seleccion invalida.")
            continue

        index = int(choice) - 1

        if not 0 <= index < len(proposals):
            print("Propuesta no encontrada.")
            continue

        approve_change(proposals[index]["id"])


if __name__ == "__main__":
    interactive_menu()