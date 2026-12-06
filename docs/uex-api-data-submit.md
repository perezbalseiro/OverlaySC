# UEX API 2.0: envío de datos al Data Center (datarunner)

Fuente: https://uexcorp.space/api y https://uexcorp.space/api/documentation/id/post_data_submit/ (consultado 2026-12-06)

## Base
- URL base: `https://api.uexcorp.uk/2.0/{recurso}`
- Respuesta: `{ "status": "ok", "data": ... }` o `{ "status": "error", "http_code": ..., "message": ... }`
- Límite general: 120 peticiones/min (172.800/día).

## Autenticación (dos credenciales)
1. **Token de aplicación** (Bearer): se crea en https://uexcorp.space/api/apps → `Authorization: Bearer <token>`
2. **Secret key de datarunner** del usuario (perfil de UEX) → cabecera `secret-key: <clave>`
   - Hace falta ser datarunner en UEX. Los nuevos tienen 90 días de evaluación con **captura obligatoria**.
- Opcional: `X-Client-Version` si se bloquea la key a una versión del cliente.

## POST /data_submit
Campos principales:
- `id_terminal` (int, obligatorio): sale de `GET /terminals` (campo `displayname` = nombre que se ve en la pantalla del terminal).
- `type`: `commodity` | `item` | `vehicle_buy` | `vehicle_rent`
- `is_production`: 1 real, 0 prueba (devuelve ids "0", no guarda nada → útil para desarrollar).
- `prices[]` (máx. 500 filas)
- `faction_affinity` (-100..100, solo commodity/item), `details`, `game_version`, `date_added` (últimos 30 días)
- `screenshot`: PNG/JPG en base64, máx. 10 MB (obligatorio en periodo de evaluación)

Fila de commodity (`prices[]`): `id_commodity`, y **o** compra **o** venta (nunca ambos en la misma fila):
- Lado venta del terminal: `price_sell`, `scu_sell`, `status_sell`
- Lado compra del terminal: `price_buy`, `scu_buy`, `status_buy`
- `is_missing` = 1 si no aparece; `quality` 0-1000; `container_sizes` "1,2,4,8,16,24,32"
- Estado de stock 1-7: 1 sin stock, 2 muy bajo, 3 bajo, 4 medio, 5 alto, 6 muy alto, 7 máximo

Ejemplo:
```json
{
  "id_terminal": 89, "type": "commodity", "is_production": 0,
  "prices": [
    { "id_commodity": 1,  "price_sell": 120, "scu_sell": 593, "status_sell": 2 },
    { "id_commodity": 24, "price_buy": 136,  "scu_buy": 529, "status_buy": 1 }
  ],
  "game_version": "4.10.3", "screenshot": "<base64>"
}
```
Respuesta: `ids_reports[]`, `date_added`, `username`.

Restricciones: `duplicated_report` si se repite lo mismo en el mismo terminal en <5 min; 429 `too_many_reports` si >1000 informes del tipo en 30 min.

## Endpoints de apoyo
- `GET /data_parameters`: si se aceptan informes (`is_accepting_reports`), versión LIVE/PTU, variación de precio permitida. Consultar al arrancar.
- `GET /terminals`, `GET /commodities`, `GET /items`, `GET /categories`, `GET /vehicles`: catálogos para mapear nombres → IDs (cachear).
- `GET /commodities_prices?id_terminal=X`: precios actuales, para mostrar en overlay y validar lo leído.
- Otros POST: `data_edit`, `user_trades_add`, `user_refineries_jobs_add`, `wallet_add`.

## Implicación para el overlay
El juego no expone los datos del terminal por API: hay que **leer la pantalla** (captura + OCR) cuando abres el terminal, mapear nombres a IDs, dejarte revisar/corregir en el overlay y enviar con la captura adjunta.
Referencia existente: SC-Datarunner-UEX (https://github.com/Shebuka/SC-Datarunner-UEX), app Windows que automatiza este flujo.
