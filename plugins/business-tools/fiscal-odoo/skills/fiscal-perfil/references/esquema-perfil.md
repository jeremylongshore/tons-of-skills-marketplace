# Esquema del perfil

El perfil es un JSON en `~/.config/fiscal-odoo/perfil.json`. Ejemplo completo en `../../../templates/perfil.ejemplo.json`.

## Campos

| Campo | Tipo | Qué guarda |
|---|---|---|
| `version` | entero | Versión del esquema. Esta página describe la `1` |
| `resuelto_el` | fecha `AAAA-MM-DD` | Última vez que se leyó de Odoo |
| `empresa.nombre_corto` | texto | Nombre para el fichero y las respuestas |
| `empresa.nif` | texto | NIF sin prefijo `ES`. Sirve para comprobar el destinatario de las facturas |
| `empresa.forma_juridica` | texto | `SL`, `SA`, `autonomo` u otra |
| `empresa.id_odoo` | entero o `null` | `id` de `res.company` |
| `odoo.version` | texto | Por ejemplo, `19.0` |
| `odoo.modo` | texto | `mcp_escritura`, `mcp_lectura` o `sin_mcp` |
| `odoo.modelos_aeat` | texto | `oca`, `enterprise` o `ninguno` |
| `odoo.importacion_extractos` | lista | `n43`, `csv`, `xlsx` |
| `fiscal.periodicidad_303` | texto | `trimestral` o `mensual` |
| `fiscal.sii` | booleano | Si la empresa está en el SII |
| `fiscal.prorrata` | booleano | Si aplica prorrata de IVA |
| `fiscal.recargo_equivalencia` | booleano | Solo comerciantes minoristas personas físicas |
| `fiscal.modelos` | lista | Modelos que presenta |
| `fiscal.umbral_revision` | número | Importe a partir del cual se revisa cada factura |
| `fiscal.criterios_gestor` | lista | `{fecha, texto}` con criterios acordados con el gestor |
| `diarios.compras`, `diarios.ventas`, `diarios.varios` | objeto | `{id, codigo, nombre}` |
| `diarios.bancos` | lista | `{id, nombre, cuenta_banco, cuenta_transitoria}` |
| `cuentas.*` | objeto | `{codigo, id}` de cada cuenta de la tabla siguiente |
| `cuentas.pagos_pendientes` | objeto | Cuenta de pagos pendientes del banco |
| `impuestos.CASO` | objeto | `{id, nombre, sufijo}` por cada caso de `data/tratamiento.json` |
| `posiciones_fiscales.SUFIJO` | objeto | `{id, nombre}` |
| `casillas.CASO` | objeto | Casillas leídas de las etiquetas cuando `tratamiento.json` no las fija |

## Cuentas que resuelve la entrevista

| Clave | Prefijo PGC | Uso |
|---|---|---|
| `iva_soportado` | 472 | Cuota deducible |
| `iva_repercutido` | 477 | Cuota devengada, incluida la autorrepercutida |
| `hp_acreedora_iva` | 4750 | Resultado del 303 a ingresar |
| `hp_acreedora_retenciones` | 4751 | IRPF retenido, se ingresa en el 111 o el 115 |
| `hp_deudora_iva` | 4700 | Resultado del 303 a compensar o devolver |
| `socios` | 551 | Cuenta corriente con socios y administradores |
| `partidas_pendientes` | 555 | Cargos sin clasificar |
| `capital` | 100 | Capital social |
| `servicios_bancarios` | 626 | Comisiones y cuotas bancarias |
| `diferencias_negativas_cambio` | 668 | Diferencias negativas de cambio |
| `diferencias_positivas_cambio` | 768 | Diferencias positivas de cambio |
| `proveedores` | 400 | Deuda con proveedores |
| `clientes` | 430 | Derechos de cobro sobre clientes |
