---
name: fiscal-cierre
description: "Recorre la lista de comprobación del cierre de un trimestre en Odoo para una empresa española: facturas del periodo registradas y sin borradores, banco conciliado, retenciones, saldos de IVA, modelos 303, 111 y 349 preparados y documentos guardados. Úsala cuando el usuario pida cerrar el trimestre, revisar si está todo antes de presentar o preparar la documentación para el gestor."
argument-hint: "[AAAA-NT]"
user-invocable: true
allowed-tools: Read, Glob
version: "1.0.6"
author: Bitclick
license: MIT
compatibility: "Claude Code. Odoo 16 a 19, Community con OCA o Enterprise, con la localización española (l10n_es). Para leer Odoo y crear borradores necesita un servidor MCP de Odoo; sin él, trabaja con los documentos que aporte el usuario."
tags: [odoo, spain, quarterly-close, accounting, iva, cierre]
metadata:
  category: contabilidad
---

# Cierre del trimestre

Esta skill recorre la lista de comprobación del cierre de un trimestre en Odoo, punto por punto.

## Overview

Cada punto se comprueba en Odoo si hay MCP, o con los datos que aporte el usuario si no lo hay.

## Prerequisites

- Perfil de la empresa.
- El periodo, como `AAAA-NT` (por ejemplo, `2026-3T`).
- Para comparar con la carpeta de facturas del periodo, lista los ficheros con `Glob` y léelos con `Read`.

## Instructions

Recorre la lista en orden:

1. **Borradores.** No quedan facturas ni asientos en borrador con fecha del periodo. Lee `account.move` con `state = draft` y fecha en el periodo.
2. **Facturas recibidas.** Todas las del periodo están registradas. Pide al usuario la carpeta o el listado del gestor y compara por proveedor, número e importe.
3. **Facturas emitidas.** La numeración es correlativa y no hay huecos.
4. **Retenciones.** Cada factura de profesional lleva su retención y está en las casillas 08 y 09 del 111.
5. **Banco.** Conciliado hasta el último día del periodo, con las verificaciones de `fiscal-conciliacion`.
6. **Partidas pendientes.** El saldo de 555 está explicado línea a línea.
7. **Saldos de IVA.** Los saldos de 472 y 477 del periodo coinciden con las casillas que calcula `fiscal-modelos`.
8. **Modelos.** 303, 111 y, si aplica, 349 preparados con `fiscal-modelos`.
9. **Fechas límite.** Indica el plazo de cada modelo según `../../data/normativa.json` y el calendario del contribuyente.
10. **Documentos.** Facturas en PDF adjuntas o guardadas en la carpeta del periodo. Los plazos de conservación los fija la normativa mercantil y tributaria: confírmalos con el gestor.
11. **Dudas para el gestor.** Lista de los casos escalados del periodo y de los criterios pendientes.

### Al cerrar el último trimestre del año

Recuerda al usuario los modelos anuales que tenga en `fiscal.modelos` (347, 390, 190 u otros) y que esta versión del plugin no los prepara: los revisa con su gestor.

## Output

Al final, presenta una tabla con el estado de cada punto: correcto, pendiente o problema.

## Error Handling

- Si un punto no se puede comprobar, porque no hay MCP o faltan permisos o datos, márcalo como pendiente y di qué falta para comprobarlo.
- Si un punto sale con problema, indica qué sub-skill lo resuelve: `fiscal-facturas`, `fiscal-conciliacion` o `fiscal-modelos`.

## Examples

Tabla ficticia de un cierre del 3T:

| Punto | Estado | Detalle |
|---|---|---|
| Borradores | Problema | Dos facturas de proveedor en borrador con fecha del periodo |
| Banco | Correcto | Conciliado hasta el 30 de septiembre, saldo igual al extracto |
| Partidas pendientes | Pendiente | 48,40 € en 555 a la espera de la factura del proveedor |
| Modelos | Correcto | 303 y 111 preparados; sin operaciones para el 349 |

## Resources

- `../../data/normativa.json`: plazos de cada modelo.
- `fiscal-facturas`, `fiscal-conciliacion` y `fiscal-modelos`: las sub-skills que resuelven cada punto.
- `fiscal-odoo`: reglas comunes de escritura en Odoo.
