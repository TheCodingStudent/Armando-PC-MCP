# SHParro: plan de implementación MCP

**Proyecto:** SHParro (`TheCodingStudent/SHParro`)  
**Propósito:** ofrecer las funciones técnicas de SHParro a asistentes como Claude mediante Model Context Protocol (MCP), sin perder su funcionamiento web independiente.  
**Estado de este documento:** propuesta técnica, no implementación confirmada.

## 1. Contexto y decisiones

SHParro es un portal de herramientas HTML/JavaScript con interfaz inspirada en VS Code y Sublime Monokai. Su estructura pública incluye `index.html`, `tools.json`, `css/shparro.css`, `js/shparro.js`, `docs/integration.html` y `Web/TRAN-ALL/`. Integra herramientas mediante iframe y registra las herramientas visibles en `tools.json`.

El despliegue real **no será GitHub Pages**: el desarrollador aloja su propio servidor y usa **Tailscale**. Todavía falta confirmar sistema operativo, runtime, configuración Serve/Funnel y topología de red. No asumir que una URL privada de Tailscale sea accesible desde un cliente de IA alojado en la nube.

**Decisión recomendada:** SHParro Web seguirá siendo independiente; agregar un núcleo de operaciones reutilizables y un servidor MCP como capa adicional. Empezar con herramientas de solo lectura y una operación geodésica de prueba. Evitar un MCP genérico que ejecute comandos del sistema.

## 2. Objetivos y límites

### Objetivos
- Permitir a clientes MCP compatibles descubrir herramientas de SHParro y ejecutar operaciones documentadas.
- Reutilizar la misma lógica de negocio desde la web y desde MCP.
- Conservar `tools.json` como catálogo visible, ampliándolo con metadatos cuando haga falta.
- Ofrecer acceso privado por Tailscale para clientes autorizados, con autenticación y registros.
- Devolver resultados estructurados y reproducibles, particularmente en cálculos geodésicos.

### Fuera del alcance inicial
- Ejecutar comandos arbitrarios, leer cualquier archivo del servidor o controlar el sistema operativo.
- Permitir que una IA invente datums, épocas, modelos geoidales o parámetros de transformación.
- Exponer el servidor MCP a Internet mediante Funnel por defecto.
- Reescribir la interfaz actual o migrar obligatoriamente todo el proyecto a un framework.
- Implementar un cliente MCP dentro del navegador en la primera fase.

## 3. Arquitectura propuesta

```text
Cliente MCP (Claude Code / Claude Desktop / otro compatible)
       |
       | MCP (stdio local o Streamable HTTP privado)
       v
SHParro MCP (adaptador, esquemas, auth, auditoría)
       |
       v
SHParro Core (funciones puras, validación, pruebas)
       ^
       |
SHParro Web (index.html, js/shparro.js, tools.json, iframe)
```

### SHParro Web
Mantener navegación, búsqueda Ctrl+K, favoritos, estados online/offline, enlaces `#tool=<id>` e integración por iframe. No acoplar el DOM a las herramientas MCP.

### SHParro Core
Extraer gradualmente cálculos y conversiones de cada herramienta a módulos sin dependencias del DOM. Las funciones deben recibir entradas explícitas y devolver objetos estructurados o errores tipados.

Ejemplo **conceptual**, no implementación de transformación:

```javascript
export function transformCoordinates(input) {
  // Validar CRS de origen/destino, unidades, época y parámetros.
  // Llamar a un motor geodésico verificado.
  // Devolver resultado con metadatos y precisión declarada.
  throw new Error('Pendiente de implementación y validación');
}
```

### SHParro MCP
Un adaptador Node.js/TypeScript puede reutilizar directamente módulos JavaScript del Core. Python también es viable, pero habría que evitar duplicar la lógica geodésica entre lenguajes. Elegir runtime según el servidor real y las dependencias de TRAN-ALL.

## 4. Herramientas MCP: catálogo incremental

| Fase | Nombre sugerido | Entrada | Salida | Estado |
|---|---|---|---|---|
| 1 | `shparro_list_tools` | Filtro opcional de categoría | Lista de ID, nombre, categoría, disponibilidad | Nueva |
| 1 | `shparro_get_tool_info` | `tool_id` | Descripción, parámetros, restricciones, versión | Nueva |
| 2 | `shparro_transform_coordinates` | Coordenadas, CRS, parámetros requeridos | Coordenadas, unidades, metadatos, advertencias | Propuesta; requiere extraer/validar lógica |
| 3 | `shparro_convert_units` | Magnitud, unidad origen/destino | Valor convertido y factor | Futura |
| 3 | `shparro_validate_coordinates` | Coordenadas, CRS y contexto | Validaciones y advertencias | Futura |

`tools.json` es un **registro de herramientas web**, no automáticamente un manifiesto de funciones ejecutables MCP. Diseñar un mapeo explícito entre IDs del catálogo y operaciones permitidas. No ejecutar dinámicamente código basado en rutas o campos arbitrarios del JSON.

### Ejemplo de resultado geodésico

```json
{
  "operation": "transform_coordinates",
  "source_crs": "EPSG:4326",
  "target_crs": "EPSG:32613",
  "input": {"longitude_deg": null, "latitude_deg": null},
  "output": null,
  "coordinate_epoch": null,
  "transformation_method": null,
  "software_version": null,
  "warnings": ["Ejemplo de esquema; no es un cálculo realizado"]
}
```

Para TRAN-ALL, confirmar exactamente qué transformaciones soporta y contrastar resultados contra casos de referencia oficiales o calculados con una biblioteca geodésica validada. Distinguir CRS, datum, elipsoide, época, alturas elipsoidales y ortométricas; no tratar una conversión UTM como equivalente a una transformación de datum.

## 5. Tailscale y conectividad

### Preferencia: red privada
- Ejecutar SHParro Web y SHParro MCP como procesos/servicios separados, o detrás de un proxy con rutas separadas.
- Para un cliente local en la misma máquina, preferir MCP por `stdio` cuando el cliente lo soporte: no requiere abrir puerto.
- Para clientes en otros dispositivos autorizados, ofrecer MCP Streamable HTTP por HTTPS privado con **Tailscale Serve**, sujeto a compatibilidad de transporte y versión.
- Restringir el acceso mediante identidad, ACL/grants de Tailscale y autenticación a nivel de aplicación según el cliente y el riesgo. Tailscale no reemplaza por sí solo la autorización de herramientas.
- Usar rutas ilustrativas como `/mcp`; no fijar un hostname hasta inspeccionar el despliegue.
- **Tailscale Funnel** hace el servicio accesible desde Internet: no activarlo salvo necesidad explícita, modelo de amenazas, autenticación robusta, límites de tráfico y revisión de seguridad.
- Un servicio cloud como Copilot Studio no entra automáticamente en la tailnet: requeriría conectividad/puente compatible y aprobado. No prometer integración directa.

### Verificaciones antes de desplegar
1. Identificar SO, runtime, usuario del servicio y puertos en uso.
2. Confirmar si se usa Serve, Funnel o solo acceso IP/MagicDNS dentro de la tailnet.
3. Verificar HTTPS, hostname, política de acceso y compatibilidad del cliente MCP.
4. Probar desde un segundo dispositivo autorizado, no desde Internet público.
5. Revisar logs y errores de autenticación sin registrar tokens.

## 6. Seguridad por diseño

- Herramientas **allowlist**: solo operaciones específicas de SHParro.
- Validación estricta de entradas con JSON Schema/Zod (Node) o equivalente; límites de tamaño, rango, tiempo y frecuencia.
- Sin ejecución de shell, acceso general a disco ni escritura arbitraria.
- Separar proceso MCP de servicios administrativos; usar usuario de mínimos privilegios.
- Autenticación y autorización de clientes; no confiar únicamente en que la URL sea difícil de adivinar.
- CORS/orígenes y protección contra DNS rebinding si hay endpoints HTTP locales accesibles desde navegadores.
- Logs de herramienta, duración, éxito/error, cliente autorizado e identificador de solicitud; no guardar datos sensibles innecesarios.
- Actualizar dependencias y fijar versiones probadas. Limitar recursos por petición.
- Si más adelante hay operaciones con efectos persistentes, implementar aprobación humana fuera del control del agente, respaldos y auditoría.

## 7. Integración opcional Web ↔ herramientas embebidas

Introducir un contrato `postMessage` **solo si existe una necesidad real** de comunicación entre la interfaz y los iframe. Por ejemplo: notificaciones de resultados, estado de carga y eventos de navegación.

```javascript
// Dentro de una herramienta del mismo origen:
window.parent.postMessage({
  source: 'SHParroTool',
  type: 'tool:result',
  version: 1,
  payload: { toolId: 'TRAN-ALL', status: 'success' }
}, window.location.origin);
```

El receptor debe verificar `event.origin`, `event.source`, versión, tipo y esquema del mensaje; usar un origen explícito para herramientas externas. **`postMessage` no es MCP** y no sustituye la API del Core.

## 8. Hoja de ruta con pruebas de aceptación

### Fase 0. Inventario y línea base
- Revisar `tools.json`, `js/shparro.js`, TRAN-ALL, documentación y despliegue Tailscale.
- Registrar versiones y crear pruebas de regresión de la interfaz.
- **Aceptación:** SHParro web funciona igual que antes de los cambios.

### Fase 1. Primer MCP real (prioridad máxima)
- Crear servidor MCP mínimo con `shparro_list_tools` y `shparro_get_tool_info`.
- Configurar Claude Code/Claude Desktop según el transporte admitido y probar una llamada desde la conversación del cliente, no solo desde un script de prueba.
- **Aceptación:** Claude lista herramientas reales desde `tools.json` y consulta una por ID; un ID inexistente devuelve error claro.

### Fase 2. Core de TRAN-ALL
- Identificar cálculos reutilizables y extraerlos sin romper la interfaz.
- Definir entradas, salidas, CRS, época y método; construir casos de prueba con tolerancias justificadas.
- **Aceptación:** interfaz web y MCP devuelven el mismo resultado para casos de referencia; errores de parámetros faltantes son explícitos.

### Fase 3. Acceso privado por Tailscale
- Configurar servicio persistente y endpoint privado HTTPS con Serve si procede.
- Aplicar autenticación, ACL/grants, logs y límites.
- **Aceptación:** cliente autorizado en otro dispositivo de la tailnet conecta; dispositivo no autorizado no accede; no hay endpoint público accidental.

### Fase 4. Escalado del catálogo
- Incorporar conversión de unidades, validación de coordenadas y otras herramientas **solo cuando existan implementaciones verificadas**.
- Versionar contratos de herramientas y mantener compatibilidad.
- **Aceptación:** pruebas automáticas por herramienta y documentación de esquemas.

### Fase 5. SHParro como cliente MCP (opcional)
- Evaluar una interfaz conversacional propia con backend que orqueste conexiones MCP externas.
- Evitar conectar directamente el navegador a servidores con credenciales privilegiadas.
- **Aceptación:** permisos por herramienta, consentimiento para acciones y aislamiento entre usuarios.

## 9. Estructura de archivos sugerida

```text
SHParro/
  index.html
  tools.json
  css/shparro.css
  js/shparro.js
  Web/TRAN-ALL/
  docs/integration.html
  core/                 # nuevo: lógica independiente del DOM
  mcp/                  # nuevo: servidor y adaptadores
  tests/                # nuevo: contratos y casos geodésicos
  docs/mcp.md           # nuevo: instalación, seguridad y uso
```

Esta estructura es ilustrativa. No mover archivos existentes sin revisar rutas relativas de iframe, importaciones y despliegue.

## 10. Preguntas abiertas que determinan la implementación

1. ¿En qué sistema corre el servidor propio: Windows, Linux, Raspberry Pi o VPS?
2. ¿Qué runtime está disponible: Node.js, Python, ambos?
3. ¿Tailscale Serve, Funnel o solo red privada sin proxy?
4. ¿Qué cliente se conectará primero: Claude Code, Claude Desktop u otro?
5. ¿TRAN-ALL tiene funciones independientes del DOM? ¿Qué transformaciones y modelos soporta realmente?
6. ¿SHParro tendrá un solo usuario o varios con permisos diferentes?

## 11. Encargo listo para otro asistente

> Analiza el repositorio público `https://github.com/TheCodingStudent/SHParro` y este plan. SHParro está alojado en un servidor propio accesible mediante Tailscale, no en GitHub Pages. Antes de escribir código, verifica sistema operativo, runtime, configuración de Tailscale y el cliente MCP elegido. Implementa primero un MCP local de solo lectura con `shparro_list_tools` y `shparro_get_tool_info`, conectándolo realmente a Claude. Mantén la interfaz existente intacta. Después propón cómo extraer el núcleo de TRAN-ALL con pruebas geodésicas verificables. No publiques endpoints ni agregues herramientas de ejecución arbitraria.

## Referencias

- Repositorio público: https://github.com/TheCodingStudent/SHParro
- Guía de integración del proyecto: https://github.com/TheCodingStudent/SHParro/blob/master/docs/integration.html
- MCP: https://modelcontextprotocol.io/
- Tailscale Serve: https://tailscale.com/kb/1312/serve
- Tailscale Funnel: https://tailscale.com/kb/1223/funnel

**Nota:** las rutas, nombres de herramientas y módulos nuevos son recomendaciones de diseño. No implican que esas funciones estén implementadas actualmente.
