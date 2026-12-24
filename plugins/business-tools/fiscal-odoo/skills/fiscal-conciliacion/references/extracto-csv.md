# Plantilla CSV de extracto bancario

Formato para importar un extracto en Odoo con el módulo `account_statement_import_sheet_file`. Escribe el fichero con extensión `.csv`, codificación UTF-8, delimitador coma y punto decimal.

```csv
Fecha,Descripcion,Contraparte,Importe,Saldo
2026-01-02,Transferencia recibida,Cliente Ejemplo SL,1210.00,6210.00
2026-01-05,Cargo tarjeta,Nube Iberica Software SL,-121.00,6089.00
2026-01-07,Comision mantenimiento,Banco,-5.00,6084.00
```

- Las cabeceras van sin tildes: una cabecera con tilde hace fallar la importación.
- `Importe` es negativo en los cargos y positivo en los abonos.
- `Saldo` es el saldo después de cada movimiento. El saldo inicial del extracto es el saldo de la primera línea menos su importe.
