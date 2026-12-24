---
name: fiscal-perfil
description: "Crea o revisa el perfil fiscal y contable de una empresa en Odoo para el plugin Fiscalidad española para Odoo: identifica diarios, cuentas del PGC, impuestos y posiciones fiscales de la localización española por su nombre técnico, y guarda el resultado en un fichero local. Úsala al empezar con una empresa nueva, cuando falte el perfil o cuando el usuario diga «configura mi empresa», «perfil fiscal» o «/fiscal-odoo perfil»."
argument-hint: "[nombre_corto_empresa]"
user-invocable: true
allowed-tools: Read, Glob
version: "1.0.6"
author: Bitclick
license: MIT
compatibility: "Claude Code. Odoo 16 a 19, Community con OCA o Enterprise, con la localización española (l10n_es). Para leer Odoo y crear borradores necesita un servidor MCP de Odoo; sin él, trabaja con los documentos que aporte el usuario."
tags: [odoo, spain, vat, configuration, iva, perfil]
metadata:
  category: contabilidad
---

# Perfil fiscal de la empresa

El perfil guarda lo que cambia de una empresa a otra: sus diarios, sus cuentas, los ids de sus impuestos y posiciones fiscales y sus criterios habituales. Las demás sub-skills lo leen en lugar de usar ids fijos.

## Overview

El perfil vive en `~/.config/fiscal-odoo/perfil.json`, fuera de cualquier repositorio. Si el usuario lleva varias empresas, usa `perfil-NOMBRE_CORTO.json`. La forma completa está en `references/esquema-perfil.md` y hay un ejemplo en `../../templates/perfil.ejemplo.json`.

**Importante:** El perfil no guarda credenciales. Las credenciales de Odoo son del servidor MCP, nunca del perfil.

## Prerequisites

- Para resolver ids automáticamente necesitas un MCP de Odoo con lectura. Sin MCP, consulta *Sin MCP*.
- Lee `../../data/tratamiento.json`: lista los casos fiscales y el nombre técnico de cada impuesto y posición fiscal.
- Busca perfiles existentes con `Glob` y léelos con `Read`.

## Instructions

### Procedimiento con MCP

1. **Elige la empresa.** Lee `res.company` (`name`, `vat`, `country_id`, `currency_id`). Si hay más de una, pregunta cuál y anota su `id`.
2. **Lee los diarios.** Busca `account.journal` de esa empresa con `type` en `purchase`, `sale`, `general` y `bank`. Si hay varios del mismo tipo, pregunta cuál se usa para facturas de proveedor, de cliente y para asientos varios. Anota todos los de banco.
3. **Resuelve los impuestos.** Busca en `ir.model.data` con `model = account.tax` y `name` que contenga `account_tax_template_` (límite 500). Para cada caso de `tratamiento.json`, encuentra el registro cuyo `name` termine en `_` más el sufijo del caso, y quédate con el que pertenece a la empresa (lee `company_id` del impuesto). Comprueba que el nombre del impuesto coincide con `nombre` o con `nombre_es`. Un Odoo con el usuario en español puede mostrar cualquiera de los dos, según cómo se instaló la localización.
4. **Si un impuesto no aparece por nombre técnico** (localización antigua o impuestos creados a mano), búscalo en `account.tax` por `type_tax_use`, `amount` y un nombre parecido a `nombre` o a `nombre_es`, y pide al usuario que confirme cuál es. Nunca adivines.
5. **Resuelve las posiciones fiscales** igual que los impuestos, con `model = account.fiscal.position` y los sufijos `l10n_es_domestic_fiscal_position`, `fp_intra` y `fp_extra`.
6. **Lee las casillas reales.** Para los casos con `casillas: null` en `tratamiento.json`, lee las etiquetas de las líneas de reparto del impuesto (`account.tax.repartition.line`, `document_type = invoice`, campo `tag_ids`) y el nombre de cada etiqueta (`account.account.tag`). Guarda el resultado en el perfil.
7. **Resuelve las cuentas** de `account.account` por código, con el prefijo que indica `references/esquema-perfil.md`. Si hay varias subcuentas con el mismo prefijo, pregunta cuál se usa.
8. **Lee la configuración del banco.** Para cada diario de banco, anota la cuenta del banco (`default_account_id`) y la transitoria (`suspense_account_id`). Anota la cuenta de pagos pendientes de los métodos de pago o, si no la hay, la de la empresa.
9. **Mira los módulos instalados.** Anota si hay importación de Norma 43 (`l10n_es_account_statement_import_n43`), de CSV o Excel (`account_statement_import_sheet_file`) y qué modelos AEAT hay (`l10n_es_aeat_mod303`, `l10n_es_aeat_mod111`, `l10n_es_aeat_mod349` u otros).
10. **Pregunta los criterios fiscales** que no están en Odoo. Consulta *Preguntas al usuario*.
11. **Muestra el resumen** en una tabla: dato, valor y de dónde sale. Pide confirmación.
12. **Guarda el fichero** en `~/.config/fiscal-odoo/`. Crea la carpeta si no existe. Añade `resuelto_el` con la fecha de hoy.

Si el perfil ya existe, compara lo que lees con lo guardado y muestra solo las diferencias antes de actualizar.

### Preguntas al usuario

Haz las preguntas de una en una o en una lista corta, y ofrece la respuesta más habitual:

- Forma jurídica: sociedad limitada, anónima, autónomo u otra. Una SL no aplica recargo de equivalencia.
- Periodicidad del 303: trimestral (lo habitual) o mensual (gran empresa, SII o devolución mensual).
- Si está en el SII.
- Si aplica prorrata de IVA.
- Qué modelos presenta: 303, 111, 115, 349, 347, 390, 190 u otros.
- Importe a partir del cual quiere revisar cada factura antes de registrarla.
- Criterios acordados con su gestor que quiera dejar escritos. Guárdalos en `criterios_gestor` con fecha y con las palabras del usuario.

### Sin MCP

Pide al usuario que exporte desde Odoo la lista de impuestos (**Contabilidad > Configuración > Impuestos**, con las columnas nombre, tipo, ámbito e importe) y la de diarios. Rellena el perfil con nombres en lugar de ids y marca `odoo.modo` como `sin_mcp`. Las sub-skills dirán al usuario qué impuesto elegir por su nombre.

## Output

- El fichero del perfil en `~/.config/fiscal-odoo/`, con la forma de `references/esquema-perfil.md`.
- La tabla del paso 11: dato, valor y de dónde sale. Si el perfil ya existía, solo las diferencias.

## Error Handling

- Si un impuesto no aparece por nombre técnico, sigue el paso 4 de *Procedimiento con MCP*.
- Si no hay MCP, sigue *Sin MCP*.

### Límites

- No cambies la configuración de Odoo (impuestos, cuentas, posiciones fiscales). Si falta algo, díselo al usuario y explica dónde se crea.
- Si la localización española no está instalada, dilo y no sigas: el plugin depende de `l10n_es`.

## Examples

Parte de la tabla del paso 11, con datos ficticios:

| Dato | Valor | De dónde sale |
|---|---|---|
| Diario de compras | Facturas de proveedores | `account.journal` con `type = purchase` |
| Impuesto de `ISP_INTRACOM_S` | 21% UE S | `ir.model.data`, sufijo `account_tax_template_p_iva21_sp_in` |
| Posición fiscal intracomunitaria | Régimen Intracomunitario | `ir.model.data`, sufijo `fp_intra` |
| Periodicidad del 303 | Trimestral | Respuesta del usuario |

## Resources

- `references/esquema-perfil.md`: forma completa del perfil y prefijo de cada cuenta.
- `../../templates/perfil.ejemplo.json`: ejemplo de perfil.
- `../../data/tratamiento.json`: casos fiscales con el nombre técnico de cada impuesto y posición fiscal.
