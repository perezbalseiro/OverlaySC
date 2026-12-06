"""Configuración de OverlaySC: se guarda en .env (junto al .exe).

FIELDS define todo lo configurable desde el menú Configuración.
"""
from __future__ import annotations

import json
import os

from appdir import DATA_DIR, ENV_PATH

TRUE = ("1", "true", "si", "sí", "yes")

# (clave, etiqueta, tipo, valor por defecto, ayuda)
FIELDS = [
    ("UEX_APP_TOKEN", "Token de aplicación de UEX", "secret", "", "uexcorp.space → API → My Apps"),
    ("UEX_SECRET_KEY", "Clave secreta de datarunner", "secret", "", "Tu perfil de UEX → Clave secreta"),
    ("HOTKEY", "Tecla de captura", "text", "f9", "Ej.: f9, f10, ctrl+shift+c"),
    ("OVERLAY_TOPMOST", "Ventana siempre encima del juego", "bool", "true", ""),
    ("OVERLAY_ALPHA", "Opacidad de la ventana", "text", "0.92", "Entre 0.3 y 1"),
    ("CAPTURE_DELAY_MS", "Espera antes de capturar (ms)", "text", "150", "Tiempo que se oculta el overlay"),
    ("CAPTURE_ALL_SCREENS", "Capturar todas las pantallas", "bool", "false", "Si el juego no está en la principal"),
    ("MATCH_CUTOFF", "Parecido mínimo de nombres", "text", "0.75", "0 a 1: para emparejar con UEX"),
    ("CACHE_HOURS", "Refrescar catálogos de UEX cada (horas)", "text", "24", "Commodities y terminales"),
    ("GAME_VERSION", "Versión del juego", "text", "", "Vacío = la LIVE actual"),
    ("REPORT_DETAILS", "Nota en cada envío", "text", "Overlay SC", ""),
    ("ATTACH_SCREENSHOT", "Adjuntar la captura al enviar", "bool", "true", ""),
    ("SAVE_CAPTURES", "Guardar las capturas en «capturas»", "bool", "true", ""),
    ("CONFIRM_REAL", "Pedir confirmación en envíos reales", "bool", "true", ""),
    ("UPDATE_CHECK", "Buscar actualizaciones al abrir", "bool", "true", "En las Releases de GitHub"),
]
NUMERIC = {"OVERLAY_ALPHA": (0.3, 1.0), "CAPTURE_DELAY_MS": (0, 5000), "MATCH_CUTOFF": (0.0, 1.0),
           "CACHE_HOURS": (0, 24 * 30)}
DEFAULTS = {k: d for k, _l, _t, d, _h in FIELDS}
KINDS = {k: t for k, _l, t, _d, _h in FIELDS}


def read_env() -> dict[str, str]:
    values: dict[str, str] = {}
    if os.path.exists(ENV_PATH):
        with open(ENV_PATH, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, val = line.split("=", 1)
                val = val.strip()
                if len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'":
                    quote, val = val[0], val[1:-1]
                    if quote == '"':
                        val = val.replace('\\"', '"')
                values[key.strip()] = val
    return values


def write_env(values: dict[str, str]) -> None:
    """Actualiza .env conservando comentarios y claves desconocidas."""
    lines: list[str] = []
    done: set[str] = set()
    if os.path.exists(ENV_PATH):
        with open(ENV_PATH, encoding="utf-8") as f:
            lines = f.read().splitlines()

    def fmt(key: str, val: str) -> str:
        if any(c in val for c in "#\"'") or val != val.strip():
            val = '"' + val.replace('"', '\\"') + '"'
        return f"{key}={val}"

    out = []
    for line in lines:
        key = line.split("=", 1)[0].strip() if "=" in line and not line.lstrip().startswith("#") else None
        if key in values:
            out.append(fmt(key, values[key]))
            done.add(key)
        else:
            out.append(line)
    for key, val in values.items():
        if key not in done:
            out.append(fmt(key, val))
    with open(ENV_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")


def get(key: str):
    """Valor ya convertido: bool para casillas, float para números, str para el resto."""
    raw = read_env().get(key, DEFAULTS.get(key, ""))
    if KINDS.get(key) == "bool":
        return raw.strip().lower() in TRUE
    if key in NUMERIC:
        try:
            lo, hi = NUMERIC[key]
            return min(hi, max(lo, float(raw)))
        except ValueError:
            return float(DEFAULTS[key])
    return raw.strip()


def migrate_config_json() -> bool:
    """Importa las claves del prototipo (config.json) si .env aún no las tiene."""
    old = os.path.join(DATA_DIR, "config.json")
    env = read_env()
    if env.get("UEX_APP_TOKEN") or not os.path.exists(old):
        return False
    try:
        cfg = json.load(open(old, encoding="utf-8"))
    except (OSError, ValueError):
        return False
    tok, key = cfg.get("app_token", ""), cfg.get("secret_key", "")
    if not tok or tok.startswith("PON_AQUI"):
        return False
    write_env({"UEX_APP_TOKEN": tok, "UEX_SECRET_KEY": key})
    return True
