---
name: fiscal-facturas
description: "Registra en Odoo, en borrador, facturas recibidas y emitidas de una empresa española: lee el PDF o el XML, decide si es factura, abono, simplificada o no factura, comprueba emisor y destinatario, asigna el caso fiscal de cada línea (IVA 21/10/4 %, exenta, no sujeta, intracomunitaria, importación de servicios con inversión del sujeto pasivo, retención de IRPF) y la cuenta del PGC, cuadra los importes y crea la factura. Úsala cuando el usuario pida registrar, revisar o corregir una factura en Odoo, o pregunte qué IVA o qué retención lleva una factura."
argument-hint: "[ruta_pdf_o_xml]"
user-invocable: true
allowed-tools: Read, Bash(pdftotext:*)
version: "1.0.6"
author: Bitclick
license: MIT
compatibility: "Claude Code. Odoo 16 a 19, Community con OCA o Enterprise, con la localización española (l10n_es). Para leer Odoo y crear borradores necesita un servidor MCP de Odoo; sin él, trabaja con los documentos que aporte el usuario."
tags: [odoo, spain, vat, invoices, iva, facturas]
metadata:
  category: contabilidad
---

# Registrar facturas

Este procedimiento lleva una factura desde el documento hasta un borrador verificado en Odoo. Funciona en los tres modos de `fiscal-odoo`: sin MCP termina en una tabla con lo que el usuario debe introducir.

## Overview

Cubre facturas recibidas y emitidas: qué tipo de documento es, el caso fiscal de cada línea, la cuenta del PGC, la validación de los importes y la creación del borrador.

**Importante:** Claude no es asesor fiscal. El caso fiscal es una propuesta. Los casos de *Escalado* los decide una persona.

## Prerequisites

- El perfil de la empresa (`~/.config/fiscal-odoo/perfil.json`). Si no existe, ejecuta antes `fiscal-perfil`. Sin perfil puedes clasificar, pero no crear nada en Odoo.
- Lee `references/tratamiento.md` (casos fiscales), `references/validez-factura.md` (qué es una factura) y `references/cuentas-pgc.md` (cuentas).
- `../../data/tratamiento.json` da el impuesto y la posición fiscal de cada caso.
- Lee el documento, las referencias y los datos con `Read`. Para un PDF, `pdftotext` (de Poppler) extrae el texto sin pedir permiso cada vez; cualquier otro comando lo pide.

## Instructions

1. **Lee el documento completo.** Para un PDF, usa `pdftotext -layout` y no te fíes del nombre del fichero. Si hay XML (Facturae, UBL o Factur-X) junto al PDF, el XML manda.
2. **Clasifica el documento** como `factura`, `abono`, `factura_simplificada` o `no_factura`, según `references/validez-factura.md`. Un recibo de pago, una proforma, un presupuesto o un albarán no se registran.
3. **Comprueba el destinatario.** Compara el NIF del destinatario con `empresa.nif` del perfil, sin el prefijo `ES`. Si es otro NIF, no la registres: es un caso de *Escalado*. En una factura emitida, el destinatario es el cliente: consulta *Facturas emitidas*.
4. **Identifica al emisor por su NIF**, nunca por el nombre. Anota su país.
5. **Extrae los datos:** número, fecha de expedición, fecha de la operación si difiere, moneda, y por cada tipo de IVA: base, tipo y cuota. Anota la retención y el total.
6. **Lee la leyenda de IVA.** «Inversión del sujeto pasivo», «reverse charge», el art. 196 de la Directiva 2006/112, el art. 84 o el art. 69 de la LIVA, o «exenta, art. 20» cambian el caso. Un mismo proveedor puede emitir unas facturas con IVA español y otras con inversión del sujeto pasivo: decide factura a factura.
7. **Asigna el caso fiscal de cada línea** con `references/tratamiento.md`. Una línea por cada combinación de base y tipo.
8. **Asigna la cuenta** según qué se compra, con `references/cuentas-pgc.md`.
9. **Valida la aritmética.** Consulta *Validación aritmética*. Si falla, no corrijas cifras: avisa.
10. **Compara el total con el cargo del banco** si lo tienes. Si no cuadran, hay IVA que no estás viendo o un pago de otro documento. Ejemplo: un cargo de 25,00 € para una factura de 20,66 € sin IVA indica 4,34 € de IVA español en otra factura del mismo proveedor.
11. **Busca duplicados.** En Odoo, busca `account.move` con el mismo proveedor y `ref` igual al número de la factura. Mismo proveedor, misma fecha y mismo total con otro número: avisa de posible duplicado.
12. **Busca o crea el proveedor** (`res.partner`) por NIF, con nombre, NIF, dirección y país. Crear un contacto es una escritura: pide permiso.
13. **Crea la factura en borrador** con las reglas de escritura de `fiscal-odoo`:
    - `move_type` por contexto: `in_invoice` (factura recibida), `in_refund` (abono recibido), `out_invoice` (emitida), `out_refund` (abono emitido).
    - `journal_id`: el diario de compras o de ventas del perfil.
    - `partner_id`, `ref` (número de la factura del proveedor), `invoice_date` (fecha de expedición). Deja que Odoo fije la fecha contable.
    - `fiscal_position_id` y, en cada línea, `account_id`, `price_unit`, `quantity` y `tax_ids` con los ids del perfil.
    - Si la factura está en otra moneda, `currency_id`. Consulta *Moneda*.
14. **Verifica el borrador:** base, cuota, retención y total deben coincidir con el documento. Lee las líneas de impuesto generadas: en la inversión del sujeto pasivo deben aparecer la cuota devengada y la deducible por el mismo importe.
15. **Adjunta el PDF** si el usuario lo pide y el servidor lo permite. Si el servidor publica en el chatter, deja la nota de la regla 9 de `fiscal-odoo` con el caso fiscal, las casillas y los avisos.
16. **Resume** en una tabla: datos de la factura, caso fiscal, impuesto, cuenta, casillas del 303 o del 111 que alimenta y avisos.

### Validación aritmética

Tolerancia: 0,01 € por línea y 0,02 € en totales.

1. Cuota de cada línea = base × tipo.
2. Suma de bases = base total. Las líneas sin impuesto, como los suplidos, cuentan en la base total.
3. Suma de cuotas = cuota total.
4. Total = base total + cuota total − retención.
5. La fecha de la factura no es posterior a hoy y no tiene más de 400 días. Si los tiene, avisa: puede afectar a un periodo ya presentado.

### Moneda

- Registra la factura en su moneda y deja que Odoo convierta con su tipo.
- Si la factura indica un tipo de cambio a euros, cópialo en el resumen como euros por unidad de la moneda de la factura. No inventes ni busques un tipo.
- Las diferencias de cambio al pagar van a 668 (negativas) o 768 (positivas).

### Facturas emitidas

Para registrar una factura emitida por la empresa:

1. Comprueba que el cliente existe por NIF. Para un cliente de la UE, el NIF-IVA debe estar dado de alta en el censo VIES para aplicar `VENTA_UE_S` o `VENTA_UE_G`. Si no lo puedes comprobar, avisa.
2. Elige el caso: `VENTA_21_S` o `VENTA_21_G` en España; `VENTA_UE_S` o `VENTA_UE_G` a empresa de la UE; `VENTA_EXTRA_S` para servicios a empresa de fuera de la UE; `EXPORTACION_G` para bienes que salen de la UE.
3. Crea el borrador con el diario de ventas del perfil.

**Importante:** No uses `0% EX G` (exportación de bienes) para un servicio prestado a un cliente de fuera de la UE: lleva la operación a la casilla 60 del 303 en vez de a la 120.

## Output

- **Con MCP con escrituras:** la factura en borrador en Odoo, verificada con el paso 14, y la nota del chatter si el servidor la permite.
- **Sin escrituras:** una tabla con lo que el usuario debe introducir en Odoo: proveedor, número, fechas, posición fiscal y, por cada línea, cuenta, impuesto e importe.
- **Siempre:** el resumen del paso 16.

## Error Handling

### Escalado

Estos casos se presentan al usuario con el problema descrito y no se registran hasta que decida:

- Proveedor español o de la UE sin NIF válido, o proveedor nuevo con un total superior a `fiscal.umbral_revision`. Un proveedor de fuera de la UE sin identificador fiscal no se escala por eso. Sin MCP no puedes saber si el proveedor es nuevo: si el total supera el umbral, pregúntalo.
- Caso `ISP_NACIONAL` o cualquier línea que no encaje en un caso: usa `REVISAR` y explica por qué.
- Recargo de equivalencia en una factura dirigida a una sociedad.
- Factura de profesional sin retención cuando la empresa es retenedora: no la añadas por tu cuenta.
- Validación aritmética fallida.
- Factura recibida con un destinatario distinto de la empresa, o sin NIF de destinatario en una factura completa.
- Bien que puede ser inmovilizado (más de un año de vida útil) o categoría `otros`.
- Proveedor de fuera de la UE que muestra un NIF-IVA de un Estado de la UE: el caso depende de qué entidad emite y desde dónde. Es un caso para el gestor.

### Errores frecuentes

1. Impuesto de venta usado en una compra, o al revés.
2. Total del banco distinto del de la factura sin investigar la diferencia.
3. Factura con IVA español registrada como inversión del sujeto pasivo.
4. Factura registrada con la fecha del pago en vez de la de expedición.
5. Retención olvidada en la factura o registrada con un impuesto de retención del trabajo.
6. Factura mixta (suscripción y crédito aplicado) con impuestos distintos en sus líneas: todas llevan el mismo.
7. Recibo de pago registrado como si fuera la factura.

## Examples

Factura ficticia de una suscripción de software de un proveedor irlandés con NIF-IVA, 100,00 € sin IVA y la leyenda «reverse charge»:

| Dato | Valor |
|---|---|
| Documento | `factura` |
| Caso fiscal | `ISP_INTRACOM_S` |
| Impuesto | `21% UE S` (o `21% EU S`, según cómo se instaló la localización) |
| Posición fiscal | La intracomunitaria del perfil (`fp_intra`) |
| Cuenta | 629 Otros servicios |
| Líneas de impuesto | Cuota devengada y deducible de 21,00 € cada una |
| Casillas del 303 | 10 y 11 (devengado), 36 y 37 (deducible) |
| Avisos | Operación para el 349 |

## Resources

- `references/tratamiento.md`: casos fiscales, cómo elegirlos y qué casillas alimentan.
- `references/validez-factura.md`: qué documento es una factura y cuál no.
- `references/cuentas-pgc.md`: cuenta del PGC según lo que se compra.
- `../../data/tratamiento.json`: impuesto, posición fiscal y casillas de cada caso.
- `fiscal-odoo`: reglas comunes de escritura en Odoo y modos de trabajo.
