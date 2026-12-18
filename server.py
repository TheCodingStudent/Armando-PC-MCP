from pathlib import Path
from mcp.server.fastmcp import FastMCP
import platform
import shutil
import ast
from datetime import datetime
from uuid import uuid4
from approvals import propose_change

# Configuracion
BASE_DIR = Path.home() / "Armando-PC-MCP"
WORKSPACE = (BASE_DIR / "workspace").resolve()

WORKSPACE.mkdir(parents=True, exist_ok=True)

BACKUP_DIR = WORKSPACE / ".backups"
BACKUP_DIR.mkdir(parents=True, exist_ok=True)


def create_backup(target: Path) -> Path:
    """
    Crea una copia de seguridad antes de modificar un archivo.
    """

    if not target.is_file():
        raise FileNotFoundError(target.name)

    # Conservar la estructura de subcarpetas
    relative_path = target.relative_to(WORKSPACE)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    unique_id = uuid4().hex[:8]

    backup_name = (
        f"{relative_path.stem}_"
        f"{timestamp}_{unique_id}"
        f"{relative_path.suffix}"
    )

    backup_folder = BACKUP_DIR / relative_path.parent
    backup_folder.mkdir(parents=True, exist_ok=True)

    backup_path = backup_folder / backup_name

    shutil.copy2(target, backup_path)

    return backup_path

# Servidor MCP
mcp = FastMCP(
    "Armando-PC-MCP",
    host="127.0.0.1",
    port=8000
)


def safe_path(filename: str) -> Path:
    """Comprueba que la ruta pertenece al workspace."""

    target = (WORKSPACE / filename).resolve()

    if not target.is_relative_to(WORKSPACE):
        raise ValueError("Acceso fuera del workspace")

    return target


@mcp.tool()
def list_files() -> list:
    """Lista archivos y carpetas del workspace autorizado."""

    return [
        {
            "name": item.name,
            "type": "directory" if item.is_dir() else "file"
        }
        for item in WORKSPACE.iterdir()
        if safe_path(item.name).is_relative_to(WORKSPACE)
    ]


@mcp.tool()
def read_file(filename: str) -> str:
    """Lee un archivo de texto del workspace autorizado."""

    target = safe_path(filename)

    if not target.is_file():
        return "El archivo no existe."

    if target.stat().st_size > 1_000_000:
        return "El archivo supera el limite de 1 MB."

    return target.read_text(encoding="utf-8")


@mcp.tool()
def system_info() -> dict:
    """Obtiene informacion basica del sistema."""

    return {
        "system": platform.system(),
        "release": platform.release(),
        "python": platform.python_version()
    }


@mcp.tool()
def create_file(filename: str, content: str) -> str:
    """
    Crea un archivo nuevo dentro del workspace.
    No permite sobrescribir archivos existentes.
    """

    target = safe_path(filename)

    if target.exists():
        return f"El archivo '{filename}' ya existe."

    allowed_extensions = {".txt", ".py", ".json", ".md"}

    if target.suffix.lower() not in allowed_extensions:
        return "Extension de archivo no permitida."

    if len(content.encode("utf-8")) > 1_000_000:
        return "El contenido supera el limite de 1 MB."

    try:
        with target.open("x", encoding="utf-8") as file:
            file.write(content)

        return f"Archivo creado: {filename}"

    except FileNotFoundError:
        return "La carpeta de destino no existe."

    except OSError as error:
        return f"No se pudo crear el archivo: {error}"


@mcp.tool()
def update_file(filename: str, old_text: str, new_text: str) -> dict:
    """
    Modifica un archivo y crea una copia de seguridad.
    """

    try:
        target = safe_path(filename)

        allowed_extensions = {".txt", ".py", ".json", ".md"}

        if target.suffix.lower() not in allowed_extensions:
            return {
                "success": False,
                "error": "Extension no permitida"
            }

        if not target.is_file():
            return {
                "success": False,
                "error": "El archivo no existe"
            }

        if target.stat().st_size > 1_000_000:
            return {
                "success": False,
                "error": "El archivo supera 1 MB"
            }

        if not old_text:
            return {
                "success": False,
                "error": "El texto original esta vacio"
            }

        content = target.read_text(encoding="utf-8")

        matches = content.count(old_text)

        if matches != 1:
            return {
                "success": False,
                "error": f"Se encontraron {matches} coincidencias"
            }

        updated = content.replace(old_text, new_text, 1)

        if len(updated.encode("utf-8")) > 1_000_000:
            return {
                "success": False,
                "error": "El archivo resultante supera 1 MB"
            }

        # Crear respaldo ANTES de modificar
        backup = create_backup(target)

        # Guardar cambios
        target.write_text(updated, encoding="utf-8")

        return {
            "success": True,
            "filename": filename,
            "backup": str(backup.relative_to(WORKSPACE)),
            "message": "Archivo actualizado correctamente"
        }

    except (OSError, UnicodeError, ValueError) as error:
        return {
            "success": False,
            "error": str(error)
        }
    

@mcp.tool()
def validate_python(filename: str) -> dict:
    """
    Valida la sintaxis de un archivo Python.
    No ejecuta el codigo.
    """

    target = safe_path(filename)

    if target.suffix.lower() != ".py":
        return {
            "valid": False,
            "error": "Solo se permiten archivos .py"
        }

    if not target.is_file():
        return {
            "valid": False,
            "error": "El archivo no existe"
        }

    if target.stat().st_size > 1_000_000:
        return {
            "valid": False,
            "error": "El archivo supera 1 MB"
        }

    try:
        source = target.read_text(encoding="utf-8")
        ast.parse(source, filename=filename)

        return {
            "valid": True,
            "filename": filename,
            "message": "Sintaxis correcta"
        }

    except SyntaxError as error:
        return {
            "valid": False,
            "filename": filename,
            "line": error.lineno,
            "error": error.msg
        }


@mcp.tool()
def restore_backup(
    filename: str,
    backup_name: str,
    confirm: bool = False
) -> dict:
    """
    Restaura un archivo desde un respaldo.

    Requiere confirmacion explicita.
    Conserva una copia del archivo actual.
    """

    try:
        target = safe_path(filename)

        if target.is_symlink():
            return {
                "success": False,
                "error": "No se permiten enlaces simbolicos"
            }

        if not target.is_file():
            return {
                "success": False,
                "error": "El archivo original no existe"
            }

        relative = target.relative_to(WORKSPACE)

        backup_folder = BACKUP_DIR / relative.parent

        # Solo aceptar nombres, no rutas
        if Path(backup_name).name != backup_name:
            return {
                "success": False,
                "error": "Nombre de respaldo invalido"
            }

        backup = backup_folder / backup_name

        if backup.is_symlink() or not backup.is_file():
            return {
                "success": False,
                "error": "El respaldo no existe"
            }

        expected_prefix = relative.stem + "_"

        if (
            not backup.name.startswith(expected_prefix)
            or backup.suffix != relative.suffix
        ):
            return {
                "success": False,
                "error": "El respaldo no corresponde al archivo"
            }

        if not confirm:
            return {
                "success": False,
                "confirmation_required": True,
                "message": "La restauracion reemplazara el contenido actual"
            }

        if backup.stat().st_size > 1_000_000:
            return {
                "success": False,
                "error": "El respaldo supera 1 MB"
            }

        # Respaldar la version actual
        previous = create_backup(target)

        # Restaurar
        shutil.copy2(backup, target)

        return {
            "success": True,
            "restored": filename,
            "previous_version": str(
                previous.relative_to(WORKSPACE)
            )
        }

    except (OSError, ValueError) as error:
        return {
            "success": False,
            "error": str(error)
        }


@mcp.tool()
def list_backups(filename: str) -> dict:
    """
    Lista los respaldos disponibles de un archivo.
    No modifica ningun archivo.
    """

    try:
        target = safe_path(filename)
        relative = target.relative_to(WORKSPACE)

        # Evitar consultar la carpeta de respaldos directamente
        if ".backups" in relative.parts:
            return {
                "success": False,
                "error": "Ruta no permitida"
            }

        backup_folder = BACKUP_DIR / relative.parent

        if not backup_folder.is_dir():
            return {
                "success": True,
                "backups": []
            }

        backups = []

        for backup in backup_folder.iterdir():

            if backup.is_symlink() or not backup.is_file():
                continue

            if not backup.name.startswith(relative.stem + "_"):
                continue

            if backup.suffix != relative.suffix:
                continue

            stat = backup.stat()

            backups.append({
                "name": backup.name,
                "size_bytes": stat.st_size,
                "modified": datetime.fromtimestamp(
                    stat.st_mtime
                ).isoformat(timespec="seconds")
            })

        backups.sort(
            key=lambda item: item["modified"],
            reverse=True
        )

        return {
            "success": True,
            "filename": filename,
            "total": len(backups),
            "backups": backups
        }

    except (OSError, ValueError) as error:
        return {
            "success": False,
            "error": str(error)
        }


@mcp.tool()
def propose_file_change(
    filename: str,
    old_text: str,
    new_text: str
) -> dict:
    """
    Propone una modificacion sin aplicarla.
    Requiere aprobacion local posterior.
    """

    try:
        return propose_change(
            filename,
            old_text,
            new_text
        )

    except (OSError, ValueError) as error:
        return {
            "success": False,
            "error": str(error)
        }


if __name__ == "__main__":
    mcp.run(transport="streamable-http")