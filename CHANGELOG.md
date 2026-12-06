# Changelog

Todas las modificaciones de Overlay SC, de la más reciente a la más antigua.
Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/). Versionado [SemVer](https://semver.org/lang/es/).

## [0.6.0] - 2026-12-06
### Cambiado
- El desplegable de terminales es ahora un buscador predictivo: escribe cualquier parte del nombre, estación, ciudad, planeta o sistema (en cualquier orden) y aparece debajo una lista de coincidencias. Enter elige la primera, ↓ recorre la lista, doble clic o Enter elige, Esc la cierra.
- Cada opción muestra ID, nombre y ubicación completa del terminal.
- El número de versión se muestra en el título de la ventana.

## [0.5.1] - 2026-12-06
### Revertido
- Se retira la detección automática del terminal por ubicación (0.5.0): no funcionaba bien. Tema aparcado. Se vuelve al comportamiento de 0.4.1.

## [0.5.0] - 2026-12-06
### Añadido (revertido en 0.5.1)
- Selección automática del terminal a partir de la ubicación leída en "YOUR INVENTORIES"; si había varios terminales en la ubicación, recordaba el elegido (`terminal_por_ubicacion.json`).

## [0.4.1] - 2026-12-06
### Revertido
- Se retira la captura automática continua (0.4.0): no funcionó y no convenció. Se vuelve a F9 = una captura por pulsación.

## [0.4.0] - 2026-12-06
### Añadido (revertido en 0.4.1)
- F9 activaba/desactivaba una lectura automática cada 1,2 s mientras se desplazaba la lista, sin ocultar el overlay.

## [0.3.2] - 2026-12-06
### Añadido
- Contador de referencias en el overlay: total, compra/venta, listas para enviar, capturas y filas añadidas en la última. Destello verde al añadir filas y rojo si la captura no se pudo leer.

## [0.3.1] - 2026-12-06
### Corregido
- Compra o venta se deduce por el formato de las filas ("SHOP QUANTITY" = compra), así que las capturas con la lista desplazada (sin cabecera IN STOCK / IN DEMAND) también se leen.
- Se ignoran las etiquetas de pestaña (BUY, SELL, MAX) al leer nombres.

## [0.3.0] - 2026-12-06
### Añadido
- `overlay_uex.py`: ventana siempre visible. F9 captura el terminal; las filas se acumulan sin duplicar; edición con doble clic (incluido el ✓ de incluir/excluir); elección de terminal; envío de prueba o real (con confirmación y captura adjunta).

## [0.2.1] - 2026-12-06
### Corregido
- Asignación de SCU y precio a la fila correcta (segunda pasada por posición vertical).
- Los textos de estado ("OUT OF STOCK"…) ya no se confunden con nombres.
- Nombres con el SCU pegado (p. ej. "AGRICULTURAL SUPPLIES 1,280 SCU") se separan y se marcan "revisar SCU".
- Se descarta el texto de los iconos (minúsculas) y se lee la ubicación aunque el OCR lea mal "YOUR INVENTORIES".

## [0.2.0] - 2026-12-06
### Añadido
- `leer_terminal.py`: lectura OCR (RapidOCR) del panel SHOP INVENTORY: nombre, estado de inventario (1-7), SCU y precio; ubicación del inventario; emparejado con el catálogo de commodities de UEX y envío opcional.

## [0.1.1] - 2026-12-06
### Cambiado
- `uex_prueba.py terminal` muestra el nombre completo del terminal (antes salían todos como "Area18").
- La opción `--lado` usa `buy` / `sell` como las pestañas del terminal.

## [0.1.0] - 2026-12-06
### Añadido
- `uex_prueba.py`: comprobación de conexión, búsqueda de IDs de terminales y commodities, y envío de prueba a `POST /data_submit` de la API 2.0 de UEX. Claves leídas de `config.json` local (no se sube al repositorio).
- `docs/uex-api-data-submit.md`: notas de la API de UEX.
