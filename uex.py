"""Cliente mínimo de la API 2.0 de UEX (https://uexcorp.space/api)."""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

import ajustes
from appdir import DATA_DIR
from changelog import VERSION

BASE = "https://api.uexcorp.uk/2.0/"
UA = f"OverlaySC/{VERSION}"


def llamar(recurso: str, params: dict | None = None, body: dict | None = None, auth: bool = False) -> dict:
    url = BASE + recurso
    if params:
        url += "?" + urllib.parse.urlencode(params)
    headers = {"Accept": "application/json", "User-Agent": UA}
    data = None
    if auth:
        headers["Authorization"] = f"Bearer {ajustes.get('UEX_APP_TOKEN')}"
        headers["secret-key"] = ajustes.get("UEX_SECRET_KEY")
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data else "GET")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            texto = r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        texto = e.read().decode("utf-8", "replace")
    except OSError as e:
        return {"status": "error", "message": f"Sin conexión con UEX: {e}"}
    try:
        return json.loads(texto)
    except json.JSONDecodeError:
        return {"status": "error", "message": texto[:500]}


def _cache(nombre: str, recurso: str, params: dict | None, convertir) -> list:
    ruta = os.path.join(DATA_DIR, nombre)
    horas = ajustes.get("CACHE_HOURS")
    if os.path.exists(ruta) and time.time() - os.path.getmtime(ruta) < horas * 3600:
        return json.load(open(ruta, encoding="utf-8"))
    r = llamar(recurso, params)
    if r.get("status") == "ok":
        datos = [convertir(x) for x in r["data"]]
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(datos, f)
        return datos
    return json.load(open(ruta, encoding="utf-8")) if os.path.exists(ruta) else []


def commodities() -> list:
    return _cache("commodities_cache.json", "commodities", None, lambda c: {"id": c["id"], "name": c["name"]})


def terminales() -> list:
    campos = ("space_station_name", "city_name", "outpost_name", "planet_name", "moon_name", "star_system_name")
    return _cache("terminals_cache.json", "terminals", {"type": "commodity"}, lambda t: {
        "id": t["id"], "name": t.get("name") or "",
        "lugar": " ".join(str(t.get(c) or "") for c in campos if t.get(c))})


def enviar(body: dict) -> dict:
    return llamar("data_submit", body=body, auth=True)
