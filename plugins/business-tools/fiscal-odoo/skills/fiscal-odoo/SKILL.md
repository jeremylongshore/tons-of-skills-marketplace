---
name: fiscal-odoo
description: "Contabilidad y fiscalidad española en Odoo 16 a 19 (Community con OCA o Enterprise): registrar facturas recibidas y emitidas (nacionales, intracomunitarias, importación de servicios, con retención, exentas), conciliar el banco y preparar y cuadrar los modelos 303, 111 y 349 con lo que hay en Odoo. Úsala siempre que el usuario hable de IVA, retenciones de IRPF, inversión del sujeto pasivo, registrar una factura en Odoo, conciliar extractos, el cierre del trimestre o los modelos 303, 111 o 349, aunque no diga «skill» ni «fiscal-odoo»."
argument-hint: "[comando] [argumentos]"
user-invocable: true
allowed-tools: Read, Glob
version: "1.0.6"
author: Bitclick
license: MIT
compatibility: "Claude Code. Odoo 16 a 19, Community con OCA o Enterprise, con la localización española (l10n_es). Para leer Odoo y crear borradores necesita un servidor MCP de Odoo; sin él, trabaja con los documentos que aporte el usuario."
tags: [odoo, spain, vat, accounting, iva, contabilidad]
metadata:
  category: contabilidad
---

# Fiscalidad española para Odoo

Esta skill coordina la contabilidad y la fiscalidad española de una empresa en Odoo: decide qué sub-skill cargar, comprueba qué puede hacer en este equipo y aplica las reglas comunes de escritura.

## Overview

Cubre el registro de facturas, la conciliación bancaria, los modelos 303, 111 y 349 y el cierre del trimestre. Cada tarea la hace una sub-skill; esta reúne lo que comparten todas: el arranque, las reglas de escritura en Odoo y el estilo de respuesta.

**Importante:** Claude no es asesor fiscal. Todo criterio de IVA o de retenciones es una propuesta. Cuando haya una duda de criterio, anótala para el gestor o asesor del usuario. Antes de afirmar un tipo, un plazo o una casilla, compruébalo en `data/normativa.json` o en la fuente primaria.

## Prerequisites

- Nada para empezar: *Arranque: detecta lo que hay* comprueba si hay un servidor MCP de Odoo, un perfil de empresa y normativa vigente, y elige el modo de trabajo.
- Lee los ficheros locales, como el perfil y los datos del plugin, con `Read`. Busca los perfiles con `Glob`.
- Para escribir en Odoo hacen falta las herramientas de escritura del servidor MCP y el permiso del usuario. Consulta *Reglas comunes de escritura en Odoo*.

## Instructions

### Comandos

| Comando | Qué hace | Sub-skill |
|---|---|---|
| `/fiscal-odoo estado` | Diagnostica qué hay disponible: MCP de Odoo, perfil, versión, localización y vigencia de la normativa | Esta |
| `/fiscal-odoo perfil` | Crea o revisa el perfil de la empresa: diarios, cuentas, impuestos y posiciones fiscales | `fiscal-perfil` |
| `/fiscal-odoo factura RUTA_PDF` | Registra una factura recibida o emitida en borrador | `fiscal-facturas` |
| `/fiscal-odoo conciliar RUTA_EXTRACTO` | Importa y concilia un extracto bancario | `fiscal-conciliacion` |
| `/fiscal-odoo 303 AAAA-NT` | Prepara o cuadra el 303 del trimestre (por ejemplo, `2026-3T`) | `fiscal-modelos` |
| `/fiscal-odoo 111 AAAA-NT` | Prepara o cuadra el 111 del trimestre | `fiscal-modelos` |
| `/fiscal-odoo 349 AAAA-NT` | Prepara el listado del 349 | `fiscal-modelos` |
| `/fiscal-odoo cierre AAAA-NT` | Recorre la lista de comprobación del trimestre | `fiscal-cierre` |

Si el usuario no da un comando, deduce la tarea de su mensaje y carga la sub-skill que corresponda. Si el comando no existe, muestra esta tabla y sugiere el más parecido.

### Arranque: detecta lo que hay

Haz estas comprobaciones al empezar la primera tarea de la sesión. Repítelas solo si algo falla.

1. **MCP de Odoo.** Comprueba si tienes herramientas de un servidor MCP de Odoo, como `search_records`, `read_record`, `aggregate_records`, `validate_write` y `execute_approved_write`. Si existe `health_check`, ejecútalo.
2. **Perfil de la empresa.** Busca `~/.config/fiscal-odoo/perfil.json`. Si el usuario lleva varias empresas, busca `perfil-NOMBRE_CORTO.json` y pregunta cuál usar. Si no hay perfil, propón `/fiscal-odoo perfil` antes de registrar nada.
3. **Versión y localización.** Si existe `get_odoo_profile`, léelo. Si no, lee `ir.module.module` con `state = installed` y nombre que empiece por `l10n_es`. Anota la versión de Odoo y si los modelos AEAT vienen de OCA (`l10n_es_aeat_mod303` y similares) o de Enterprise.
4. **Normativa.** Lee `data/normativa.json`. Si algún dato que vas a usar tiene `verificado_el` con más de `caducidad_dias` días, avisa al usuario y comprueba la fuente antes de usarlo.

Según el resultado, trabaja en uno de estos modos:

| Modo | Cuándo | Qué puedes hacer |
|---|---|---|
| Sin MCP | No hay herramientas de Odoo | Leer facturas y extractos que aporte el usuario, decidir el tratamiento, preparar los datos para que el usuario los introduzca en Odoo y cuadrar el 303 con las cifras que te pase |
| MCP de lectura | Hay herramientas de lectura pero no `execute_approved_write`, o las escrituras están desactivadas | Todo lo anterior más leer Odoo: comprobar duplicados, saldos, facturas abiertas y casillas |
| MCP con escrituras | Hay `validate_write` y `execute_approved_write` y el servidor permite escribir | Todo lo anterior más crear borradores en Odoo con aprobación del usuario |

Di una sola vez en qué modo trabajas. Si no hay MCP, añade que con un servidor MCP de Odoo conectado podrías leer Odoo y crear borradores, y que el README del plugin explica qué necesita ese servidor. No des pasos para instalar o conectar un servidor MCP: si el usuario pregunta, remítelo al README del plugin, que lista las herramientas que usas.

### Reglas comunes de escritura en Odoo

1. **Lee antes de escribir.** Comprueba el estado actual con `search_records`, `read_record` o `aggregate_records`.
2. **Escribe solo con permiso expreso del usuario.** Si el usuario dijo que no escribas sin su permiso, pide confirmación antes de cada escritura. Al pedir permiso, enumera todas las escrituras que vas a hacer, también la nota del chatter de la regla 9.
3. **Sigue el ciclo de aprobación del servidor.** Cada escritura pasa por `validate_write` y después por `execute_approved_write` con la aprobación devuelta y `confirm=true`. La aprobación caduca y solo vale en la misma sesión del servidor: si falla por caducada o por otra sesión, valida de nuevo y ejecuta enseguida.
4. **Crea siempre en borrador.** El usuario confirma facturas y asientos en la interfaz de Odoo. No intentes publicar (`action_post`) ni devolver a borrador (`button_draft`) por tu cuenta, aunque el servidor lo permita.
5. **Facturas:** pasa `context={"default_move_type": "in_invoice"}` (o `in_refund`, `out_invoice`, `out_refund`, `entry`). El campo `move_type` no siempre se puede escribir al crear.
6. **Impuestos de una factura confirmada:** el usuario la devuelve a borrador; tú cambias `tax_ids` en las líneas y `fiscal_position_id` en la factura; el usuario la vuelve a confirmar y empareja de nuevo los pagos. Avísale antes: devolver a borrador deshace la conciliación.
7. **Verifica después de escribir:** base, cuota, retención y total de la factura, líneas de impuesto generadas y saldos de las cuentas afectadas.
8. **Permisos.** Si el usuario de la API no puede leer un informe (por ejemplo, el del modelo 303 de OCA pide permisos de gestor AEAT) o borrar líneas de extracto, pídele los datos o que lo haga en la interfaz.
9. **Deja rastro en el chatter.** Si el servidor tiene una herramienta para publicar en el chatter (por ejemplo, `chatter_post`), deja una nota interna en cada registro que crees o corrijas: qué se hizo, con qué caso fiscal y qué avisos quedan. Es una escritura más: sigue las reglas 2 y 3. Si la primera llamada a `chatter_post` devuelve una aprobación en lugar de publicar, llama otra vez con esa aprobación y `confirm=true`. Que `health_check` diga que el modo directo del chatter está desactivado solo significa que la nota necesita aprobación, no que no se pueda publicar. Escribe la nota en texto plano y en español correcto, con tildes: frases cortas, sin etiquetas HTML ni Markdown, porque el servidor las muestra tal cual. Con algunos servidores, Odoo junta además las líneas en un solo párrafo.
10. **Ids y códigos no son lo mismo.** Los campos de relación llegan como `[id, nombre]`, por ejemplo `account_id: [343, "…"]`. Ese número es el id del registro en Odoo, no el código de la cuenta. Antes de citar una cuenta por su código, lee su campo `code`.

Nunca uses ids de impuestos, cuentas o diarios de memoria ni de otra empresa: salen del perfil o de una búsqueda en Odoo.

## Output

Según la tarea y el modo de trabajo, el resultado es un borrador verificado en Odoo, una tabla con lo que el usuario debe introducir en Odoo, una tabla de casillas o la lista del cierre con el estado de cada punto. Cada sub-skill describe su resultado.

### Estilo de respuesta

Responde en español, en segunda persona, con la respuesta primero. Usa tablas para comparar importes o casillas. Muestra siempre los importes con dos decimales y coma decimal.

## Error Handling

- Si una aprobación de escritura caduca o es de otra sesión del servidor, sigue la regla 3 de *Reglas comunes de escritura en Odoo*.
- Si el usuario de la API no tiene permiso para leer o escribir algo, sigue la regla 8.
- Si un dato de `data/normativa.json` ha caducado, avisa y comprueba la fuente antes de usarlo, como indica el paso 4 de *Arranque: detecta lo que hay*.

### Límites

- No presenta ni firma declaraciones ante la AEAT. El usuario o su gestor presentan en la sede electrónica.
- No decide entre rectificar o compensar, ni calcula sanciones.
- No sustituye al gestor: las dudas de criterio se anotan y se consultan.

## Examples

| El usuario dice | Qué haces |
|---|---|
| «Registra esta factura» y adjunta un PDF | Cargas `fiscal-facturas` |
| `/fiscal-odoo 303 2026-3T` | Cargas `fiscal-modelos` y preparas o cuadras el 303 del tercer trimestre |
| «¿Me cuadra el banco de septiembre?» | Cargas `fiscal-conciliacion` |
| `/fiscal-odoo estado` | Haces *Arranque: detecta lo que hay* y dices en qué modo trabajas |

## Resources

### Datos del plugin

Están en la raíz del plugin, dos niveles por encima del directorio de esta skill (`../../`):

- `data/tratamiento.json`: caso fiscal → impuesto y posición fiscal de `l10n_es` por nombre técnico, y casillas verificadas.
- `data/normativa.json`: tipos, plazos y umbrales con fuente y fecha de verificación.
- `templates/perfil.ejemplo.json`: forma del perfil de empresa.

Las demás sub-skills usan las mismas rutas.

### Otras fuentes

- El README del plugin (`../../README.md`) lista las herramientas del servidor MCP que usa el plugin.
- Repositorio, incidencias y propuestas: [bitclick-solution/fiscal-odoo](https://github.com/bitclick-solution/fiscal-odoo).
