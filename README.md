# Overlay SC

Overlay para Star Citizen que lee los terminales de commodities y envía los precios al Data Center de [UEX](https://uexcorp.space/).
Versión actual: ver [VERSION](VERSION) y [CHANGELOG.md](CHANGELOG.md).

## Prototipo de envío a UEX

Requisitos: Python 3.9 o superior en Windows (https://www.python.org/downloads/). No hace falta instalar nada más.

1. Copia esta carpeta a tu PC.
2. Copia `config.ejemplo.json` como `config.json` y pon tu token de aplicación y tu clave secreta (las nuevas, regeneradas).
3. Abre una terminal en la carpeta y ejecuta:

```
python uex_prueba.py comprobar
python uex_prueba.py terminal "Area18"
python uex_prueba.py commodity "Laranite"
python uex_prueba.py enviar --terminal <ID> --commodity <ID> --lado buy --precio 120 --scu 500 --estado 4
```

Sin `--real` el envío es de prueba (`is_production: 0`): UEX valida todo pero no guarda nada y devuelve `ids_reports` con "0".
Opcional: `--captura ruta\a\captura.png` para adjuntar la imagen del terminal.

- `--lado buy`: pestaña BUY del terminal (lo que tú compras).
- `--lado sell`: pestaña SELL del terminal (lo que tú vendes).
  Se asume que UEX usa la perspectiva del jugador, como en su web; el envío de prueba lo confirmará.
- `--estado`: 1 sin stock, 2 muy bajo, 3 bajo, 4 medio, 5 alto, 6 muy alto, 7 máximo.

No compartas `config.json` con nadie.

## Leer un terminal desde una captura (OCR)

Instala una vez: `pip install rapidocr_onnxruntime pillow`

```
python leer_terminal.py captura.png                              (solo lee y muestra la tabla)
python leer_terminal.py captura.png --terminal 12 --enviar       (envío de prueba con la captura)
python leer_terminal.py captura.png --terminal 12 --enviar --real
```

- Lee el panel SHOP INVENTORY: pestaña BUY (IN STOCK) o LOCAL MARKET VALUE (SELLABLE CARGO / IN DEMAND).
- Para cada fila: nombre, estado de inventario (1-7), SCU y precio. Los nombres se emparejan con el catálogo de UEX (se guarda en `commodities_cache.json` un día).
- Solo lee las filas visibles: si la lista tiene más, desplázala y haz otra captura.
- Las filas marcadas "revisar SCU" tienen el número pegado al nombre y pueden estar mal leídas. Corrígelas antes de un envío real.
- El ID del terminal no aparece en pantalla; la ubicación del inventario (p. ej. Levski) ayuda a elegirlo con `uex_prueba.py terminal`.

## Overlay (ventana siempre visible)

Instala una vez: `pip install rapidocr_onnxruntime pillow keyboard`
Arranca: `python overlay_uex.py`  (Star Citizen en modo Borderless para que se vea encima)

1. Abre un terminal de commodities y pulsa **F9**. El overlay se esconde un instante, captura la pantalla y lee el panel.
2. Si la lista es larga, desplázala y pulsa F9 otra vez: las filas se acumulan sin duplicar.
3. Elige el terminal arriba (se filtra solo con la ubicación leída; escribe para buscar).
4. Revisa: amarillo = revisar. Doble clic para editar una celda; doble clic en ✓ para incluir/excluir la fila.
   En la columna UEX puedes escribir un nombre y se empareja solo.
5. "Enviar prueba" (no guarda nada) o "Enviar REAL" (pide confirmación). Se adjunta la última captura.

Las capturas quedan en la carpeta `capturas/`. Si F9 no responde dentro del juego, ejecuta la consola como administrador.
