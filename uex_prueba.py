"""Prototipo de envío de datos al Data Center de UEX (API 2.0).

Solo usa la biblioteca estándar de Python 3.9+.
Las claves se leen de config.json (junto a este script), nunca se escriben en el código.

Uso:
  python uex_prueba.py comprobar
  python uex_prueba.py terminal "Area18"
  python uex_prueba.py commodity "Laranite"
  python uex_prueba.py enviar --terminal 89 --commodity 1 --lado buy --precio 120 --scu 593 --estado 4
  (añade --real para que el envío cuente de verdad; sin él va con is_production=0)
"""
import argparse
import base64
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "https://api.uexcorp.uk/2.0/"
CONFIG = Path(__file__).with_name("config.json")
UA = "overlay-sc-prototipo/0.1"


def cargar_config():
    if not CONFIG.exists():
        sys.exit(f"Falta {CONFIG.name}. Copia config.ejemplo.json a config.json y rellena tus claves.")
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    for k in ("app_token", "secret_key"):
        if not cfg.get(k) or cfg[k].startswith("PON_AQUI"):
            sys.exit(f"Rellena '{k}' en {CONFIG.name}.")
    return cfg


def llamar(recurso, params=None, body=None, cfg=None):
    url = BASE + recurso
    if params:
        url += "?" + urllib.parse.urlencode(params)
    headers = {"Accept": "application/json", "User-Agent": UA}
    data = None
    if cfg:
        headers["Authorization"] = f"Bearer {cfg['app_token']}"
        headers["secret-key"] = cfg["secret_key"]
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data else "GET")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            texto = r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        texto = e.read().decode("utf-8", "replace")
    try:
        return json.loads(texto)
    except json.JSONDecodeError:
        return {"status": "error", "message": texto[:500]}


def cmd_comprobar(_):
    r = llamar("data_parameters")
    if r.get("status") != "ok":
        sys.exit(f"Error: {r}")
    d = r["data"]
    g = d.get("global", d)
    print("Respuesta de data_parameters:")
    print(json.dumps(g, indent=2, ensure_ascii=False)[:1500])
    cargar_config()
    print("\nconfig.json encontrado y con las dos claves.")


def buscar(recurso, texto, campos):
    r = llamar(recurso)
    if r.get("status") != "ok":
        sys.exit(f"Error: {r}")
    t = texto.lower()
    return [x for x in r["data"] if any(t in str(x.get(c) or "").lower() for c in campos)]


def cmd_terminal(a):
    res = buscar("terminals", a.texto, ("name", "displayname", "nickname", "code"))
    res = [x for x in res if x.get("type") == "commodity"] or res
    for x in res[:30]:
        print(f"{x['id']:>6}  {x.get('type',''):<10} {x.get('name')}  [{x.get('nickname') or ''}]  ({x.get('star_system_name','')})")
    print(f"{len(res)} resultado(s)")


def cmd_commodity(a):
    res = buscar("commodities", a.texto, ("name", "code"))
    for x in res[:30]:
        print(f"{x['id']:>6}  {x.get('code',''):<8} {x['name']}")
    print(f"{len(res)} resultado(s)")


def cmd_enviar(a):
    cfg = cargar_config()
    suf = a.lado
    fila = {"id_commodity": a.commodity}
    if a.falta:
        fila["is_missing"] = 1
    else:
        fila[f"price_{suf}"] = a.precio
        if a.scu is not None:
            fila[f"scu_{suf}"] = a.scu
        if a.estado is not None:
            fila[f"status_{suf}"] = a.estado
    body = {
        "id_terminal": a.terminal,
        "type": "commodity",
        "is_production": 1 if a.real else 0,
        "prices": [fila],
        "details": "Prototipo overlay SC",
    }
    if a.captura:
        img = Path(a.captura).read_bytes()
        body["screenshot"] = base64.b64encode(img).decode("ascii")
    vista = {**body, "screenshot": "<omitida>"} if a.captura else body
    print("Enviando:\n" + json.dumps(vista, indent=2, ensure_ascii=False))
    r = llamar("data_submit", body=body, cfg=cfg)
    print("\nRespuesta:\n" + json.dumps(r, indent=2, ensure_ascii=False))


def main():
    p = argparse.ArgumentParser(description="Prototipo de envío a UEX")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("comprobar", help="Comprueba conexión y config.json").set_defaults(f=cmd_comprobar)
    t = sub.add_parser("terminal", help="Busca el ID de un terminal")
    t.add_argument("texto"); t.set_defaults(f=cmd_terminal)
    c = sub.add_parser("commodity", help="Busca el ID de un commodity")
    c.add_argument("texto"); c.set_defaults(f=cmd_commodity)
    e = sub.add_parser("enviar", help="Envía un reporte de commodity")
    e.add_argument("--terminal", type=int, required=True)
    e.add_argument("--commodity", type=int, required=True)
    e.add_argument("--lado", choices=["buy", "sell"], required=True,
                   help="Pestaña del terminal en el juego: buy (tú compras) o sell (tú vendes)")
    e.add_argument("--precio", type=float)
    e.add_argument("--scu", type=int)
    e.add_argument("--estado", type=int, choices=range(1, 8), help="1 sin stock ... 7 máximo")
    e.add_argument("--falta", action="store_true", help="El commodity no aparece en el terminal")
    e.add_argument("--captura", help="Ruta a una captura PNG/JPG del terminal")
    e.add_argument("--real", action="store_true", help="Envío real (is_production=1)")
    e.set_defaults(f=cmd_enviar)
    a = p.parse_args()
    if a.cmd == "enviar" and not a.falta and a.precio is None:
        p.error("--precio es obligatorio salvo con --falta")
    a.f(a)


if __name__ == "__main__":
    main()
