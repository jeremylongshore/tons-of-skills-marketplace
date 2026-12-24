---
name: fiscal-modelos
description: "Prepara, cuadra y contabiliza los modelos 303 (IVA), 111 (retenciones de IRPF) y 349 (operaciones intracomunitarias) de una empresa española con los datos de Odoo: calcula las casillas desde las etiquetas de los impuestos, compara lo presentado con Odoo y encuentra cada diferencia, crea el asiento de liquidación y concilia el pago. Úsala cuando el usuario hable del 303, el 111 o el 349, de cuadrar un trimestre, de un asiento de liquidación de IVA o de IVA que no se dedujo."
argument-hint: "[303|111|349] [AAAA-NT]"
user-invocable: true
allowed-tools: Read
version: "1.0.6"
author: Bitclick
license: MIT
compatibility: "Claude Code. Odoo 16 a 19, Community con OCA o Enterprise, con la localización española (l10n_es). Para leer Odoo y crear borradores necesita un servidor MCP de Odoo; sin él, trabaja con los documentos que aporte el usuario."
tags: [odoo, spain, vat, tax-returns, iva, modelo-303]
metadata:
  category: contabilidad
---

# Modelos 303, 111 y 349

Esta skill cubre el ciclo de una declaración: preparar los datos, compararlos con Odoo, contabilizar el resultado y comprobar el pago.

## Overview

**Importante:** Claude no presenta modelos ante la AEAT y no decide entre rectificar o compensar. Presenta el usuario o su gestor en la sede electrónica. Antes de citar un plazo o una casilla, compruébalo en `../../data/normativa.json` o en la fuente.

### Modelos

| Modelo | Qué es | Periodicidad habitual | Cuándo aplica |
|---|---|---|---|
| 303 | Autoliquidación de IVA | Trimestral (mensual en algunos casos) | Siempre que la empresa repercute o soporta IVA |
| 111 | Retenciones de IRPF del trabajo y de actividades profesionales | Trimestral | Si hay nóminas o facturas de profesionales con retención |
| 115 | Retenciones por alquiler de local | Trimestral | Si la empresa paga un alquiler con retención |
| 349 | Operaciones intracomunitarias | Trimestral o mensual | Si hay compras o ventas de bienes o servicios con empresas de la UE |
| 347 | Operaciones con terceros por encima del umbral anual | Anual | Si algún tercero supera el umbral de `normativa.json` |
| 390 | Resumen anual de IVA | Anual | Según obligación |

Los plazos del 303 y del 111 están en `normativa.json`. Con domiciliación bancaria el plazo termina antes: compruébalo en el calendario del contribuyente de la AEAT.

## Prerequisites

- Perfil de la empresa con `fiscal.modelos`, `fiscal.periodicidad_303`, las cuentas de IVA y retenciones y el diario de operaciones varias.
- Facturas del periodo registradas y banco conciliado. Si no, recorre antes `fiscal-facturas` y `fiscal-conciliacion`.
- Lee la normativa y los datos del plugin con `Read`.

## Instructions

### Calcular las casillas desde Odoo

Cada impuesto de `l10n_es` lleva etiquetas con la casilla que alimenta, como `mod303[28]` o `mod111[09]`. Úsalas en lugar de una tabla fija:

1. Lee las líneas de impuesto del periodo: `account.move.line` con `parent_state = posted`, `date` dentro del periodo y `tax_tag_ids` no vacío.
2. Agrupa por etiqueta con `aggregate_records` (suma de `balance`) o, si no está disponible, suma tú las líneas leídas.
3. Traduce cada etiqueta a casilla y cambia el signo según corresponda: en Odoo el IVA devengado y las bases de venta salen en negativo (haber).
4. Si el usuario puede abrir el informe del modelo en Odoo (OCA o Enterprise), pídele el importe de cada casilla para comparar.

Casillas principales del 303 que alimenta la localización española:

| Casillas | Contenido |
|---|---|
| 07 y 09 | Base y cuota devengada al 21 % (la 08 es el tipo) |
| 10 y 11 | Adquisiciones intracomunitarias: base y cuota devengada |
| 12 y 13 | Otras operaciones con inversión del sujeto pasivo (servicios de fuera de la UE, inversión nacional): base y cuota devengada |
| 28 y 29 | Cuotas soportadas en operaciones interiores corrientes: base y cuota deducible, incluida la autorrepercutida de las casillas 12 y 13 |
| 36 y 37 | Adquisiciones intracomunitarias corrientes: base y cuota deducible |
| 59 | Entregas y prestaciones intracomunitarias exentas |
| 60 | Exportaciones y operaciones asimiladas |
| 120 | Operaciones no sujetas por reglas de localización |

El resto de casillas (totales, resultado, compensaciones) las calcula el formulario de la AEAT. Si necesitas una casilla que no está en la tabla, lee la etiqueta en Odoo y compruébala en las instrucciones del modelo vigente.

El fichero `.txt` de la declaración (formato de ancho fijo) sirve solo como comprobación. No lo decodifiques a ciegas: pide al usuario las casillas del PDF presentado.

### Cuadrar Odoo con lo presentado

Usa este procedimiento cuando lo que calcula Odoo difiere de la declaración presentada o preparada por el gestor.

1. **Pide las casillas presentadas** del PDF: devengado, deducible, resultado y compensaciones.
2. **Calcula las de Odoo** con *Calcular las casillas desde Odoo* y los saldos de 472, 477 y 4751 del periodo.
3. **Haz la tabla** de casillas: presentado, Odoo y diferencia. Una diferencia simétrica (mismo importe en devengado y deducible) es un error de clasificación sin efecto en el resultado; la diferencia neta es la que mueve el resultado.
4. **Busca el origen de cada diferencia:**
   - Suma las bases de las facturas del periodo por caso fiscal.
   - Prueba combinaciones de facturas que den la base presentada: una coincidencia exacta es la pista.
   - Compara el total de cada factura con su cargo en el banco para detectar IVA no visto.
5. **Clasifica cada hallazgo:**
   - Factura que falta en Odoo: regístrala con `fiscal-facturas`.
   - Factura mal tratada en Odoo: corrige el impuesto con la regla 6 de `fiscal-odoo`.
   - Factura no declarada: IVA deducible no aprovechado. Consulta *IVA no deducido*.
   - Factura declarada que no está en el periodo: posible error de la declaración. Avisa.
6. **Repite el cálculo** tras corregir. La diferencia entre Odoo y lo presentado debe quedar explicada por completo.

### Asiento de liquidación del 303

Haz el asiento **con las cifras presentadas**, no con las de Odoo, para que el pago concilie exactamente:

| Cuenta | Debe | Haber |
|---|---|---|
| 477 IVA repercutido | Total devengado | |
| 472 IVA soportado | | Total deducible |
| 4750 Hacienda acreedora por IVA | | Resultado a ingresar |

- Diario de operaciones varias del perfil, fecha del último día del periodo y referencia con el modelo, el periodo y el justificante.
- Si el resultado sale a compensar o a devolver, el saldo va a 4700 en lugar de 4750.
- Las diferencias que quedan en 472 y 477 son saldos reales que se arrastran. Anótalos para el periodo siguiente.

### Conciliar el pago

1. El usuario importa el cargo bancario del modelo y lo asienta contra 4750.
2. Concilia los dos apuntes de 4750 (cargo y liquidación) en **Contabilidad > Apuntes contables**: filtra la cuenta, selecciona los dos apuntes y usa **Acción > Conciliar**.
3. Verifica: los dos apuntes conciliados con el mismo `full_reconcile_id`, saldo de 4750 a cero y banco igual al extracto. Un saldo a cero sin conciliar deja apuntes abiertos.
4. Para el 111, la cuenta 4751 no suele admitir conciliación: compruébala por saldo. Lo retenido menos lo pagado debe coincidir con lo pendiente.

### IVA no deducido

Si el cuadre muestra IVA soportado que no se dedujo, hay dos caminos. Decide el usuario con su gestor:

- **Deducirlo en un periodo posterior**, dentro del plazo de `iva.plazo_ejercicio_deduccion` de `normativa.json`. El saldo queda en 472 y en el siguiente 303 se añade a mano en las casillas 28 y 29, porque Odoo recoge las facturas por su fecha contable.
- **Rectificar la autoliquidación:** la gestiona el gestor en la sede electrónica.

Presenta las dos opciones con el importe en juego, sin decidir.

### Modelo 111

- Se declara lo retenido en el periodo. Las retenciones a profesionales van a las casillas 08 y 09 (actividades económicas); las del trabajo, a la 02 y 03 o la 05 y 06. Comprueba con las etiquetas que cada retención está en su casilla.
- Si una retención aparece después de presentar el 111, hace falta una declaración complementaria. Dilo con el importe y el periodo, y deja que el usuario o su gestor la presenten.

### Modelo 349

Si hay casos `ISP_INTRACOM_S`, `ISP_INTRACOM_G`, `VENTA_UE_S` o `VENTA_UE_G` en el periodo, prepara el listado por operador: NIF-IVA, nombre, clave de operación e importe. Confirma las claves con el gestor. Si el módulo del 349 está instalado, compara con su cálculo.

## Output

- La tabla de casillas: presentado, Odoo y diferencia, con el origen de cada diferencia.
- El asiento de liquidación en borrador, con las cifras presentadas.
- El listado del 349 por operador, si aplica.
- Al final, la lista de comprobación tras presentar.

### Lista de comprobación tras presentar

| Comprobación | Esperado |
|---|---|
| Casillas presentadas guardadas | PDF y justificante en la carpeta del periodo |
| Asiento de liquidación | Confirmado, con las cifras presentadas |
| 4750 y 4751 | Pago conciliado y saldos comprobados |
| Saldos de 472 y 477 | Explicados y anotados para el periodo siguiente |
| Retenciones | Todas las del periodo están en el 111, en su casilla |
| Operaciones intracomunitarias | 349 revisado si aplica |
| Banco | Igual al extracto |

## Error Handling

- Si no puedes leer el informe del modelo en Odoo por permisos, pide al usuario las casillas del PDF, como indica la regla 8 de `fiscal-odoo`.
- Si una diferencia entre Odoo y lo presentado sigue sin explicar, no la des por cerrada: preséntala al usuario con lo que has comprobado.
- Si la cuenta 4751 no admite conciliación, compruébala por saldo, como indica el paso 4 de *Conciliar el pago*.
- Si aparece una retención después de presentar el 111, consulta *Modelo 111*.

## Examples

Datos ficticios de un 3T:

- Presentado: devengado 2.310,00 €, deducible 420,00 €, resultado 1.890,00 €.
- Odoo: deducible 441,00 €, resultado 1.869,00 €.
- Diferencia: 21,00 €. Origen: una factura de 100,00 € con IVA al 21 % registrada en Odoo que no se incluyó en la declaración.
- Decisión del usuario con su gestor: deducirla en el 4T. Casillas 28 y 29 del 4T aumentadas a mano en 100,00 € y 21,00 €.

## Resources

- `../../data/normativa.json`: plazos, tipos y umbrales con fuente y fecha de verificación.
- `../../data/tratamiento.json`: casillas de cada caso fiscal.
- `fiscal-facturas` y `fiscal-conciliacion`: registrar las facturas que faltan y conciliar el banco antes de cuadrar.
- `fiscal-odoo`: reglas comunes de escritura en Odoo.
