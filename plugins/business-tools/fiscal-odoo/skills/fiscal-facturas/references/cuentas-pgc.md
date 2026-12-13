# Cuentas del Plan General Contable

Asigna la cuenta de cada línea según **qué se compra**, no quién lo vende. Busca la subcuenta concreta de la empresa por prefijo en Odoo o en el perfil. Si hay varias subcuentas con el mismo prefijo, pregunta cuál usa la empresa.

## Gastos por naturaleza

| Categoría | Qué incluye | Cuenta |
|---|---|---|
| `software_saas` | Suscripciones de software, SaaS, licencias, API, consumo de modelos de IA, plataformas | 629 Otros servicios |
| `hosting_dominios` | Alojamiento, servidores, nube, dominios, certificados, correo profesional | 629 Otros servicios |
| `telecomunicaciones` | Teléfono, fibra, móvil | 628 Suministros |
| `suministros` | Luz, agua, gas | 628 Suministros |
| `combustible` | Carburante | 628 Suministros |
| `servicios_profesionales` | Consultoría, diseño, desarrollo y otros servicios profesionales, de autónomos o de empresas, incluido el servicio de prevención ajeno | 623 Servicios de profesionales independientes |
| `asesoria_gestoria` | Gestoría, asesoría contable o fiscal | 623 |
| `juridico_notaria_registro` | Abogados, notaría, Registro Mercantil | 623 |
| `comisiones_bancarias` | Comisiones, cuotas de cuenta, TPV, pasarelas de pago | 626 Servicios bancarios y similares |
| `publicidad_marketing` | Anuncios, patrocinios, marketing | 627 Publicidad, propaganda y relaciones públicas |
| `seguros` | Primas de seguros | 625 Primas de seguros |
| `transporte_mensajeria` | Mensajería, portes, envíos | 624 Transportes |
| `viajes` | Billetes, hoteles, desplazamientos | 629 Otros servicios |
| `reparacion_mantenimiento` | Reparación y mantenimiento de equipos o instalaciones | 622 Reparaciones y conservación |
| `arrendamientos` | Alquiler de local, coworking, renting | 621 Arrendamientos y cánones |
| `formacion` | Cursos, libros, documentación | 629 Otros servicios |
| `restauracion_dietas` | Comidas y dietas | 629 Otros servicios |
| `cuotas_asociaciones` | Cuotas de asociaciones y colegios profesionales | 629 Otros servicios |
| `material_oficina` | Papelería y consumibles | 629 Otros servicios |
| `mercaderias` | Productos comprados para revenderlos tal cual | 600 Compras de mercaderías |
| `materias_primas` | Materiales que se transforman en el producto | 601 Compras de materias primas |
| `subcontratacion` | Trabajos encargados a otra empresa que forman parte de lo que se vende | 607 Trabajos realizados por otras empresas |
| `tributos` | Tasas e impuestos no recuperables: municipales y tasas administrativas | 631 Otros tributos |
| `inmovilizado` | Equipos, mobiliario o software con licencia perpetua que duran más de un año | Escalado |
| `otros` | Nada de lo anterior encaja | 629, con revisión |

Reglas:

- `mercaderias` solo si el negocio revende ese producto. Un servicio nunca es `mercaderias`.
- Ante la duda entre dos categorías, elige la más específica y explica la duda.
- La cuenta depende de qué se compra, no del impuesto: una línea exenta o un suplido llevan la cuenta de su naturaleza.

## Cuentas de impuestos, bancos y socios

| Cuenta | Uso |
|---|---|
| 472 Hacienda Pública, IVA soportado | Cuota deducible |
| 477 Hacienda Pública, IVA repercutido | Cuota devengada, incluida la autorrepercutida |
| 4750 Hacienda Pública, acreedora por IVA | Resultado del 303 a ingresar |
| 4751 Hacienda Pública, acreedora por retenciones practicadas | IRPF retenido, se ingresa en el 111 o el 115 |
| 4700 Hacienda Pública, deudora por IVA | Resultado del 303 a compensar o devolver |
| 551 Cuenta corriente con socios y administradores | Lo que la empresa debe a un socio que pagó de su bolsillo, o al revés |
| 555 Partidas pendientes de aplicación | Cargos sin clasificar hasta que llegue la factura o decida el gestor |
| 100 Capital social | Aportación de capital |
| 400 Proveedores | Deuda abierta con proveedores de mercaderías y materiales |
| 410 Acreedores por prestaciones de servicios | Deuda abierta con quien presta servicios. En la localización española de Odoo es la cuenta a pagar por defecto de los contactos nuevos: no la cambies a la 400 si el proveedor presta servicios |
| 430 Clientes | Cobros pendientes de clientes |
| 572 Bancos | Saldo del banco |
| 668 Diferencias negativas de cambio | Pérdida por tipo de cambio al pagar |
| 768 Diferencias positivas de cambio | Ganancia por tipo de cambio al pagar |

## Ingresos

| Cuenta | Uso |
|---|---|
| 700 Ventas de mercaderías | Venta de productos comprados para revender |
| 705 Prestaciones de servicios | Venta de servicios |
