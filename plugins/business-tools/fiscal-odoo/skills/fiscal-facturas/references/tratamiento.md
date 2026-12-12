# Casos fiscales

Asigna a cada línea de una factura un caso de esta lista cerrada. El impuesto, la posición fiscal y las casillas de cada caso están en `../../../data/tratamiento.json`; los ids concretos de la empresa, en el perfil.

Los nombres de impuesto de las tablas son los de Odoo en inglés. Si Odoo tiene la traducción al español de la localización, cambian: `G` pasa a `B` (bienes), `EU` a `UE`, `RC` a `ISP`, `WHI` a `Ret IRPF` y `EXEMPT` a `Exent`. Que el usuario trabaje en español no basta: según cómo se instaló la localización, un Odoo en español puede mostrar los nombres en inglés. Los dos nombres de cada impuesto están en `tratamiento.json` (`nombre` y `nombre_es`); acepta cualquiera de los dos.

## Compras

| Caso | Cuándo | Impuesto `l10n_es` |
|---|---|---|
| `IVA_21_S` | Servicio con IVA español al 21 %: software, alojamiento, suscripciones, consultoría, gestoría | `21% S` |
| `IVA_21_G` | Bien corriente con IVA español al 21 % | `21% G` |
| `IVA_21_IG` | Bien de inversión con IVA español al 21 % | `21% IG` |
| `IVA_10_S` / `IVA_10_G` | Tipo reducido: hostelería, restauración, transporte de viajeros | `10% S` / `10% G` |
| `IVA_4_S` / `IVA_4_G` | Tipo superreducido: libros, prensa, alimentos básicos, medicamentos | `4% S` / `4% G` |
| `EXENTO` | Exenta del art. 20 LIVA: seguros, sanidad, formación reglada, servicios financieros. La factura suele citar el artículo | `0% EXEMPT OP` |
| `NO_SUJETO_S` | Servicio no sujeto o localizado fuera de España, sin IVA y sin inversión del sujeto pasivo | `0% S EXEMPT NS` |
| `ISP_INTRACOM_S` | Servicio de proveedor de la UE con NIF-IVA, sin IVA en factura y con mención a inversión del sujeto pasivo o al art. 196 de la Directiva 2006/112 | `21% EU S` |
| `ISP_INTRACOM_G` | Bien comprado a proveedor de la UE, sin IVA en factura | `21% EU G` |
| `ISP_EXTRACOM_S` | Servicio de proveedor de fuera de la UE (EE. UU., Reino Unido, Suiza), sin IVA español. La empresa se autorrepercute el IVA (art. 84.Uno.2.º LIVA) | `21% EX S` |
| `IMPORTACION` | Bien de fuera de la UE con DUA e IVA liquidado en aduana | `21% EX G` |
| `ISP_NACIONAL` | Inversión del sujeto pasivo entre empresas españolas: obras, chatarra, ciertos productos electrónicos. Siempre se escala | `21% RC` |
| `SUPLIDO` | Importe pagado por cuenta de la empresa, sin IVA, identificado como suplido | Sin impuesto |
| `IRPF_15` | Retención del 15 % a profesionales: abogados, notaría, registro, consultores autónomos | `15% WHI` |
| `IRPF_7` | Retención del 7 % a profesionales en el inicio de su actividad | `7% WHI` |
| `IRPF_ALQUILER` | Retención por alquiler de local | `19% WH lease` (modelo 115) |
| `REVISAR` | Cualquier línea que no encaje o de la que no estés seguro | Escalado |

## Ventas

| Caso | Cuándo | Impuesto `l10n_es` |
|---|---|---|
| `VENTA_21_S` / `VENTA_21_G` | Servicio o bien vendido en España al 21 % | `21% S` / `21% G` (de venta) |
| `VENTA_UE_S` | Servicio a empresa de otro Estado de la UE con NIF-IVA válido | `0% EU S` |
| `VENTA_UE_G` | Entrega intracomunitaria de bienes | `0% EU G` |
| `VENTA_EXTRA_S` | Servicio a empresa de fuera de la UE, no sujeto por reglas de localización (art. 69 LIVA) | `0% S NS`. `0% EX S` también va a la casilla 120: úsalo si es el que usa la empresa |
| `EXPORTACION_G` | Bienes que salen de la UE | `0% EX G` |

## Reglas

- **Inversión del sujeto pasivo:** la cuota se autorrepercute. Genera IVA devengado y deducible por el mismo importe: el efecto neto en el resultado del 303 es cero, pero cada cuota va a su casilla.
- **País del emisor, no la marca:** decide entre `ISP_INTRACOM_S` e `ISP_EXTRACOM_S` por el país de la entidad que emite la factura. La filial europea de una empresa de EE. UU. es intracomunitaria; la matriz de EE. UU. es extracomunitaria.
- **Proveedor extranjero que cobra IVA español** (por ejemplo, un marketplace registrado en España): es `IVA_21_S` o `IVA_21_G` con la posición fiscal nacional, no inversión del sujeto pasivo.
- **No mezcles un impuesto de venta en una compra.** Tampoco uses `0% EX S` de compra cuando la factura admite inversión del sujeto pasivo: el 303 deja de recoger la operación.
- **Retención:** es una línea de impuesto adicional (`IRPF_15` o `IRPF_7`) junto al IVA, sin cambiar la base. Usa siempre la retención de actividades profesionales, nunca una de rendimientos del trabajo (`15% WHI worker`, `15% WHI monies…`): estas llevan a las casillas 02 y 03 del 111 en vez de a la 08 y 09.
- **Varios tipos en una factura:** una línea por cada base y tipo.
- **Gastos con IVA no deducible:** atenciones a clientes, regalos y gastos de representación. Clasifica el caso normal y avisa: el usuario decide con su gestor si deduce.
- **Vehículos y combustible:** deducción habitual del 50 % salvo afectación exclusiva. Avisa.
- **Línea a 0,00** de un servicio sin consumo: el mismo caso que el resto de la factura.
- **Criterio cambiado por el gestor:** si el gestor cambia el tratamiento de un proveedor, cámbialo en todas las facturas del periodo y anótalo en `fiscal.criterios_gestor` del perfil.

## Casillas

Para saber a qué casillas va un impuesto, usa `casillas` de `data/tratamiento.json`. Si es `null`, léelas de Odoo: son las etiquetas `mod303[NN]`, `mod111[NN]`, `mod115[NN]` o `mod390[NN]` de las líneas de reparto del impuesto.
