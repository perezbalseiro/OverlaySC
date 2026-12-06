"""Historial de cambios de OverlaySC.

Versión X.Y.Z:
- X (mayor): cambio grande en cómo se usa o se instala la aplicación.
- Y (menor): función nueva.
- Z (parche): corrección o mejora pequeña.

Añade cada cambio nuevo AL PRINCIPIO de la lista y sube VERSION.
"""

VERSION = "1.0.1"

CHANGELOG = [
    ("1.0.1", "06/12/2026", [
        "Cada Release incluye ahora OverlaySC-vX.Y.Z.zip con la carpeta completa, igual que en el PC: OverlaySC.exe, el código en «codigo» y la carpeta «capturas».",
        "Las notas de la Release explican qué descargar y que «Source code» solo lleva el código.",
    ]),
    ("1.0.0", "06/12/2026", [
        "La aplicación pasa a ser un único ejecutable: OverlaySC.exe.",
        "Menú superior con «Configuración», «Changelog», «Buscar actualizaciones» y «Salir».",
        "Todo lo ajustable se configura desde el menú Configuración y se guarda en .env (sustituye a config.json, que se importa solo la primera vez).",
        "Configurables: claves de UEX, tecla de captura, ventana siempre encima, opacidad, espera al capturar, capturar todas las pantallas, parecido mínimo de nombres, refresco de catálogos, versión del juego, nota de los envíos, adjuntar y guardar capturas, confirmación de envíos reales y búsqueda de actualizaciones.",
        "Al abrir, OverlaySC busca versiones nuevas en las Releases de GitHub y ofrece descargarlas e instalarlas.",
        "OverlaySC.exe se compila automáticamente en GitHub al publicar una versión nueva.",
        "Mismo criterio que BotSC: versión en el título, changelog con fecha y estructura del código.",
    ]),
    ("0.6.0", "06/12/2026", [
        "El desplegable de terminales es ahora un buscador predictivo: escribe parte del nombre, estación, ciudad, planeta o sistema (en cualquier orden) y aparece una lista de coincidencias.",
        "Enter elige la primera, ↓ recorre la lista, doble clic o Enter elige, Esc la cierra.",
        "Cada opción muestra ID, nombre y ubicación del terminal.",
    ]),
    ("0.5.1", "06/12/2026", [
        "Se retira la detección automática del terminal por ubicación (no funcionaba bien). Tema aparcado.",
    ]),
    ("0.5.0", "06/12/2026", [
        "Selección automática del terminal según la ubicación leída en «YOUR INVENTORIES» (retirada en 0.5.1).",
    ]),
    ("0.4.1", "06/12/2026", [
        "Se retira la captura automática continua: se vuelve a F9 = una captura por pulsación.",
    ]),
    ("0.4.0", "06/12/2026", [
        "F9 activaba/desactivaba una lectura automática cada 1,2 s (retirada en 0.4.1).",
    ]),
    ("0.3.2", "06/12/2026", [
        "Contador de referencias: total, compra/venta, listas para enviar, capturas y filas añadidas en la última.",
        "Destello verde al añadir filas y rojo si la captura no se pudo leer.",
    ]),
    ("0.3.1", "06/12/2026", [
        "Compra o venta se deduce por el formato de las filas: se leen también las listas desplazadas sin cabecera.",
        "Se ignoran las etiquetas de pestaña (BUY, SELL, MAX).",
    ]),
    ("0.3.0", "06/12/2026", [
        "Overlay: ventana siempre visible, F9 captura el terminal y las filas se acumulan sin duplicar.",
        "Edición con doble clic, elección de terminal y envío de prueba o real con la captura adjunta.",
    ]),
    ("0.2.1", "06/12/2026", [
        "SCU y precio se asignan a la fila correcta.",
        "Los estados («OUT OF STOCK»…) ya no se confunden con nombres.",
        "Nombres con el SCU pegado se separan y se marcan «revisar SCU».",
        "Se descarta el texto de los iconos y se lee la ubicación aunque el OCR lea mal «YOUR INVENTORIES».",
    ]),
    ("0.2.0", "06/12/2026", [
        "Lectura OCR del panel SHOP INVENTORY: nombre, estado (1-7), SCU y precio, emparejados con el catálogo de UEX.",
    ]),
    ("0.1.1", "06/12/2026", [
        "La búsqueda de terminales muestra el nombre completo.",
        "Compra/venta con los nombres de las pestañas del terminal (buy/sell).",
    ]),
    ("0.1.0", "06/12/2026", [
        "Primera versión: conexión con la API de UEX, búsqueda de IDs y envío de prueba a data_submit.",
    ]),
]


def as_text() -> str:
    lines = []
    for version, date, changes in CHANGELOG:
        lines.append(f"v{version} · {date}")
        lines.extend(f"  • {c}" for c in changes)
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"
