# Fiscalidad española para Odoo

Plugin gratuito de Claude Code que registra tus facturas en Odoo con el IVA y la retención correctos, concilia el banco y cuadra los modelos 303, 111 y 349 antes de que los presentes. Todo queda en borrador para que una persona lo revise.

**Importante:** Claude no es asesor fiscal. Cada criterio es una propuesta con su fuente, las dudas se anotan para tu gestor y el plugin no presenta modelos ante la AEAT.

## Comandos

| Comando | Qué hace |
|---|---|
| `/fiscal-odoo estado` | Diagnostica qué hay disponible: MCP de Odoo, perfil, versión, localización y vigencia de la normativa |
| `/fiscal-odoo perfil` | Crea o revisa el perfil de la empresa: diarios, cuentas, impuestos y posiciones fiscales |
| `/fiscal-odoo factura RUTA` | Registra una factura recibida o emitida en borrador |
| `/fiscal-odoo conciliar RUTA` | Importa y concilia un extracto bancario |
| `/fiscal-odoo 303 AAAA-NT` | Prepara o cuadra el 303 del trimestre, por ejemplo `2026-3T` |
| `/fiscal-odoo 111 AAAA-NT` | Prepara o cuadra el 111 del trimestre |
| `/fiscal-odoo 349 AAAA-NT` | Prepara el listado del 349 |
| `/fiscal-odoo cierre AAAA-NT` | Recorre la lista de comprobación del trimestre |

No hace falta usar los comandos: también puedes escribir como hablas, por ejemplo «¿Qué IVA lleva una factura de un proveedor irlandés que no cobra IVA?».

## Conectar con Odoo

El plugin funciona sin conexión a Odoo: Claude clasifica la factura y te dice qué introducir. Si ya tienes conectado en Claude Code un servidor MCP de Odoo con estas herramientas, Claude lo usa para leer Odoo y crear borradores:

| Herramienta | Para qué la usa | Tipo |
|---|---|---|
| `health_check` | Comprobar la conexión con Odoo | Lectura, opcional |
| `get_odoo_profile` | Leer la versión de Odoo, el idioma y los módulos instalados | Lectura, opcional |
| `search_records` | Buscar facturas, contactos, impuestos, cuentas y diarios | Lectura |
| `read_record` | Leer un registro concreto | Lectura |
| `aggregate_records` | Sumar importes por cuenta, impuesto o periodo | Lectura |
| `validate_write` | Validar una escritura y obtener su aprobación | Escritura |
| `execute_approved_write` | Ejecutar una escritura que has aprobado | Escritura |
| `chatter_post` | Dejar una nota interna en el historial del registro | Escritura, opcional |

Con solo las herramientas de lectura, Claude consulta Odoo pero no escribe. Cada escritura pide tu permiso, y las facturas y los asientos se crean siempre en borrador.

Dos servidores de Bitclick, la autora del plugin, tienen estas herramientas:

- [bitclick-odoo-mcp](https://pypi.org/project/bitclick-odoo-mcp/): gratuito y de código abierto (MIT). Se ejecuta en tu equipo; su página explica cómo configurarlo.
- MCP Connect: alojado y de pago, sin instalar nada. Consulta *Publicidad*.

## Qué contiene

Instrucciones en Markdown y datos en JSON. El plugin no incluye hooks, servidores MCP ni programas que se ejecuten solos. Guarda el perfil de tu empresa en `~/.config/fiscal-odoo/`.

## Privacidad

- Bitclick no recibe ningún dato: el plugin no tiene servidor propio ni telemetría.
- Claude lee los ficheros que le indicas, como facturas y extractos. Si conectas un servidor MCP de Odoo, lee tu Odoo y crea borradores a través de él después de que apruebes cada escritura. Esos datos incluyen nombres, NIF y direcciones de tus clientes y proveedores.
- El plugin guarda el perfil de tu empresa en tu equipo, en `~/.config/fiscal-odoo/perfil.json`: nombre, NIF y configuración contable. No guarda credenciales.
- Lo que Claude procesa lo trata Anthropic según tu plan de Claude. Si conectas MCP Connect, tus datos de Odoo pasan por ese servicio según su [política de privacidad](https://conectoreserp.es/privacidad).

## Publicidad

Publicidad de Bitclick, autora de este plugin:

| Producto | Para qué |
|---|---|
| [MCP Connect](https://conectoreserp.es/?utm_source=github&utm_medium=plugin&utm_campaign=fiscal-odoo&utm_content=readme-plugin#precios) | Conecta tu Odoo con Claude sin instalar nada. Tiene prueba gratuita |
| [Copiloto para Odoo](https://conectoreserp.es/?utm_source=github&utm_medium=plugin&utm_campaign=fiscal-odoo&utm_content=readme-plugin) | Para que tu equipo o tu gestoría consulten Odoo sin Claude Code. En beta privada, por invitación |

No hace falta ninguno de los dos: el plugin funciona con cualquier servidor MCP de Odoo que tenga las herramientas de *Conectar con Odoo*, y también sin servidor. Los enlaces llevan parámetros UTM para medir las visitas que llegan desde este README. No son enlaces de afiliado.

## Licencia

[MIT](LICENSE). Código, documentación y forma de contribuir en [bitclick-solution/fiscal-odoo](https://github.com/bitclick-solution/fiscal-odoo).

Odoo es una marca de Odoo S.A. Este proyecto no está afiliado a Odoo S.A. ni cuenta con su aprobación.
