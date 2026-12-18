import asyncio

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


async def main():

    url = "http://127.0.0.1:8000/mcp"

    async with streamable_http_client(url) as (
        read,
        write,
        _
    ):
        async with ClientSession(read, write) as session:

            await session.initialize()

            print("\n=== HERRAMIENTAS DISPONIBLES ===")

            tools = await session.list_tools()

            for tool in tools.tools:
                print(f"- {tool.name}")

            print("\n=== INFORMACION DEL SISTEMA ===")

            result = await session.call_tool(
                "system_info",
                arguments={}
            )

            print(result.content)

            print("\n=== ARCHIVOS ===")

            result = await session.call_tool(
                "list_files",
                arguments={}
            )

            print(result.content)

            print("\n=== LECTURA DE ARCHIVO ===")

            result = await session.call_tool(
                "read_file",
                arguments={"filename": "prueba.txt"}
            )

            print(result.content)

            print("\n=== CREACION DE ARCHIVO ===")

            result = await session.call_tool(
                "create_file",
                arguments={
                    "filename": "nuevo_proyecto.py",
                    "content": "print('Hola desde Armando-PC-MCP')"
                }
            )

            print(result.content)

            print("\n=== MODIFICACION DE ARCHIVO ===")

            result = await session.call_tool(
                "update_file",
                arguments={
                    "filename": "nuevo_proyecto.py",
                    "old_text": "Hola desde Armando-PC-MCP",
                    "new_text": "Archivo modificado mediante MCP"
                }
            )

            print(result.content)

            print("\n=== VERIFICACION ===")

            result = await session.call_tool(
                "read_file",
                arguments={
                    "filename": "nuevo_proyecto.py"
                }
            )

            print(result.content)

            print("\n=== VALIDACION PYTHON ===")

            result = await session.call_tool(
                "validate_python",
                arguments={
                    "filename": "nuevo_proyecto.py"
                }
            )

            print(result.content)

            print("\n=== PRUEBA DE RESPALDO ===")

            result = await session.call_tool(
                "update_file",
                arguments={
                    "filename": "nuevo_proyecto.py",
                    "old_text": "Archivo modificado mediante MCP",
                    "new_text": "Sistema de respaldos funcionando"
                }
            )

            print(result.content)

            print("\n=== RESTAURAR RESPALDO ===")

            result = await session.call_tool(
                "restore_backup",
                arguments={
                    "filename": "nuevo_proyecto.py",
                    "backup_name": "nuevo_proyecto_20261218_135712_078147_975a30f7.py",
                    "confirm": True
                }
            )

            print(result.content)

            print("\n=== RESPALDOS DISPONIBLES ===")

            result = await session.call_tool(
                "list_backups",
                arguments={
                    "filename": "nuevo_proyecto.py"
                }
            )

            print(result.content)

            print("\n=== PROPUESTA DE CAMBIO ===")

            result = await session.call_tool(
                "propose_file_change",
                arguments={
                    "filename": "nuevo_proyecto.py",
                    "old_text": "Archivo modificado mediante MCP",
                    "new_text": "Cambio aprobado por Armando"
                }
            )

            print(result.content)

            result = await session.call_tool(
                "propose_file_change",
                arguments={
                    "filename": "nuevo_proyecto.py",
                    "old_text": "Archivo modificado mediante MCP",
                    "new_text": "Mi primer cambio aprobado"
                }
            )

            print(result.content)



if __name__ == "__main__":
    asyncio.run(main())