# Qué es una factura válida

## Factura completa

Según el art. 6 del Reglamento de facturación (RD 1619/2012), una factura completa contiene: número y, en su caso, serie; fecha de expedición; nombre o razón social y NIF del emisor y del destinatario; domicilio de ambos; descripción de las operaciones; base imponible; tipo o tipos de IVA; cuota; fecha de la operación si difiere de la de expedición; e importe total.

## Factura simplificada

Una factura simplificada (art. 7) puede omitir los datos del destinatario. Se admite hasta 400 €, IVA incluido, o hasta 3.000 € en los sectores del art. 4.2: ventas al por menor, hostelería, transporte de personas, aparcamientos y peajes, entre otros. Consulta los límites en `../../../data/normativa.json`.

Para deducir el IVA de una simplificada, debe llevar el NIF y el domicilio de la empresa destinataria y la cuota desglosada. Si le falta cualquiera de los tres, el IVA no es deducible. Regístrala como gasto por el total, en una sola línea sin impuesto, y avisa de que el IVA no es deducible.

## Clasificación del documento

| Tipo | Cuándo |
|---|---|
| `factura` | Cumple lo anterior. Si el destinatario no es la empresa del perfil, sigue siendo `factura`, pero no se registra: consulta *Destinatario* |
| `abono` | Factura rectificativa: serie R, importes negativos o texto «abono» o «rectificativa». Se registra como abono (`in_refund` o `out_refund`) con importes positivos |
| `factura_simplificada` | Ticket o recibo sin datos completos del destinatario |
| `no_factura` | Presupuesto, proforma, pedido, albarán, confirmación de compra, recordatorio de pago, aviso de «tu factura está disponible», nómina, contrato, extracto bancario, publicidad o recibo de pago |

Reglas:

- Una proforma o un albarán nunca se registran, aunque lleven todos los datos.
- Un recordatorio de pago que adjunta la factura se procesa por el adjunto.
- Un **recibo o justificante de pago** (*Receipt*, *Payment receipt*) no es una factura aunque repita número, proveedor e importes. Muchos proveedores envían en el mismo correo la factura (*Invoice*) y el recibo (*Receipt*): registra solo la factura. Decide por el título del documento: *Invoice* o *Factura* es factura aunque lleve el sello *Paid*; *Receipt* o *Recibo* no es factura aunque cite el número de la factura.
- Un PDF con varias facturas: trata cada una por separado y avisa.

## Identificación por NIF

Normaliza el NIF: mayúsculas, sin espacios, guiones ni puntos, y sin el prefijo `ES` para los españoles.

| Formato | Patrón | Ejemplo ficticio |
|---|---|---|
| NIF de persona física | 8 dígitos y letra de control | `12345678Z` |
| NIE | X, Y o Z, 7 dígitos y letra | `X1234567L` |
| NIF de entidad | Letra, 7 dígitos y carácter de control | `B12345674` |
| IVA intracomunitario | Prefijo ISO del país y número | `IE1234567T`, `DE123456788` |
| Ventanilla única de la UE para empresas de fuera de la UE | `EU` y 9 dígitos | `EU000000000` |

- Un número `EU` y 9 dígitos es el registro de ventanilla única de una empresa de fuera de la UE: es válido, y el país del emisor sigue siendo el de su dirección.
- Si el emisor es de fuera de la UE y no muestra identificador fiscal, déjalo vacío.
- Si el NIF no valida por formato, avisa.

## Destinatario

- Si figura el NIF de la empresa del perfil, la factura es suya.
- Si figura otro NIF, no es una factura de la empresa aunque haya llegado a su buzón: no se registra y se escala.
- Si no figura NIF de destinatario en una factura completa recibida, se escala.
- Estas reglas son para facturas recibidas. En una factura emitida, el destinatario es el cliente.
