# OverlaySC: overlay de Star Citizen para enviar precios a UEX

**Descarga:** en la [última Release](https://github.com/perezbalseiro/OverlaySC/releases/latest) baja `OverlaySC-vX.Y.Z.zip` (carpeta completa: `OverlaySC.exe`, `codigo\` y `capturas\`), descomprímelo donde quieras y abre `OverlaySC.exe`. También puedes bajar solo `OverlaySC.exe` y ponerlo en una carpeta propia. El «Source code (zip)» lo añade GitHub siempre y solo lleva el código, sin el .exe. La primera vez se abre la Configuración para que pongas tus claves de UEX. OverlaySC avisa solo cuando hay una versión nueva y se actualiza con un clic.

Lee con OCR los terminales de commodities del juego (pestañas **BUY** y **LOCAL MARKET VALUE**) y envía los precios al Data Center de [UEX](https://uexcorp.space/) con tu cuenta de datarunner.

## Cómo se usa
1. Pon Star Citizen en modo **Borderless** (ventana sin bordes) para que el overlay se vea encima.
2. Abre un terminal de commodities y pulsa **F9** (configurable). El overlay se esconde un instante, captura la pantalla y añade las filas leídas: nombre, estado de inventario (1-7), SCU y precio.
3. Si la lista es larga, desplázala y pulsa F9 otra vez: las filas se acumulan sin duplicar. El contador de arriba muestra cuántas referencias llevas.
4. Elige el terminal en el buscador: escribe parte del nombre, estación, ciudad, planeta o sistema (en cualquier orden). Enter elige la primera sugerencia, ↓ recorre la lista, Esc la cierra.
5. Revisa la tabla: amarillo = revisar. Doble clic para editar una celda; doble clic en ✓ para incluir o excluir la fila. En la columna UEX puedes escribir un nombre y se empareja solo.
6. **Enviar prueba** (UEX lo valida pero no guarda nada) o **Enviar REAL** (pide confirmación). Se adjunta la última captura.

## Menú
- **Configuración**: claves de UEX, tecla de captura, ventana siempre encima, opacidad, espera al capturar, capturar todas las pantallas, parecido mínimo de nombres, refresco de catálogos, versión del juego, nota de los envíos, adjuntar y guardar capturas, confirmación de envíos reales y búsqueda de actualizaciones. Se guarda en `.env`; se aplica al guardar.
- **Changelog**: historial de versiones con fecha.
- **Buscar actualizaciones**: comprueba si hay una versión nueva en GitHub (también se hace sola al abrir).
- **Salir**: cierra la aplicación (recuerda la posición de la ventana).

## Claves de UEX
- **Token de aplicación**: créalo en https://uexcorp.space/api/apps (My Apps).
- **Clave secreta de datarunner**: en tu perfil de UEX → Clave secreta. Tu cuenta tiene que ser datarunner.

## Carpeta de OverlaySC
- `OverlaySC.exe` la aplicación
- `.env` tu configuración (contiene tus claves: no la compartas)
- `commodities_cache.json`, `terminals_cache.json` catálogos de UEX guardados
- `capturas/` capturas que aportaron filas (desactivable)
- `overlay.log` registro

Ninguno de estos archivos se sube nunca al repositorio (ver `.gitignore`). Si vienes del prototipo, el `config.json` se importa solo la primera vez.

## Desarrollo
Con Python 3.10+:
- Probar sin compilar: `pip install -r requirements.txt` y `python overlaysc.py` (usa los datos de la carpeta de arriba, o la que indique la variable `OVERLAYSC_DATA`).
- Generar el .exe: `python compilar.py` (genera el icono desde `logo.png` y deja `OverlaySC.exe` en la carpeta de arriba; `--dist CARPETA` para elegir otra).

## Publicar una versión nueva
1. Añade los cambios al principio de `changelog.py` y sube `VERSION` (mayor = cambio grande de uso o instalación, menor = función nueva, parche = corrección).
2. Sube los cambios a `main`.
3. En GitHub, pestaña **Actions → Release OverlaySC.exe → Run workflow** (o sube una etiqueta `vX.Y.Z`). GitHub compila `OverlaySC.exe` en Windows y crea la Release con el .exe y el .zip de la carpeta completa, con las notas del changelog. Los OverlaySC instalados la detectan al abrirse.

## Archivos del código
- `overlaysc.py` punto de entrada
- `panel.py` ventana principal (Tkinter): menú, captura, buscador de terminales, tabla y envío
- `ocr.py` lectura OCR del panel SHOP INVENTORY (RapidOCR)
- `uex.py` API de UEX: catálogos con caché y envío a `data_submit`
- `ajustes.py` campos de Configuración y lectura/escritura de `.env`
- `appdir.py` rutas de datos
- `changelog.py` versión actual e historial de cambios (añadir cada cambio arriba y subir VERSION)
- `updater.py` busca e instala versiones nuevas desde las Releases de GitHub
- `compilar.py` genera OverlaySC.exe
- `.github/workflows/release.yml` compila y publica la Release al crear una etiqueta vX.Y.Z
- `logo.png` logo del ejecutable; `OverlaySC.ico` se genera a partir de él
- `docs/uex-api-data-submit.md` notas de la API de UEX

## Limitaciones a tener en cuenta
- El juego no ofrece los datos de los terminales: se leen de la pantalla. Si cambia el diseño del terminal, hay que ajustar `ocr.py`.
- Solo se leen las filas visibles: desplaza la lista y vuelve a capturar.
- El ID del terminal no aparece en pantalla: se elige en el buscador.
- Algunos números pegados al nombre se leen mal; esas filas salen en amarillo para revisarlas.
