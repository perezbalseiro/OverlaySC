"""Lee una captura de un terminal de commodities de Star Citizen y prepara el envío a UEX.

Requisitos:  pip install rapidocr_onnxruntime pillow
Uso:
  python leer_terminal.py captura.png
  python leer_terminal.py captura.png --terminal 12 --enviar          (envío de prueba)
  python leer_terminal.py captura.png --terminal 12 --enviar --real   (envío real)
"""
import argparse
import difflib
import json
import re
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image
from rapidocr_onnxruntime import RapidOCR

AQUI = Path(__file__).resolve().parent
CACHE = AQUI / "commodities_cache.json"

ESTADOS = [  # orden importa: VERY antes que LOW/HIGH
    ("OUTOFSTOCK", 1), ("VERYLOWINVENTORY", 2), ("VERYHIGHINVENTORY", 6),
    ("LOWINVENTORY", 3), ("MEDIUMINVENTORY", 4), ("HIGHINVENTORY", 5), ("MAXINVENTORY", 7),
]
ETIQUETAS = ("SHOPQUANTITY", "AVAILABLECARGOSIZE", "SHOPINVENTORY", "LOCALMARKETVALUE",
             "PLANETSERVICES", "CURRENTBALANCE", "QUALITY")
CABECERAS = {"INSTOCK": "buy", "SELLABLECARGO": "sell", "INDEMAND": "sell", "NODEMAND": "sell"}

RE_PRECIO = re.compile(r"([0-9OIlL][0-9OIlL,.\s]*)\s*/\s*SCU", re.I)
RE_SCU = re.compile(r"(?<!/)([0-9OIlL][0-9OIlL,.]*)\s*(SCU|UNITS)\s*$", re.I)
RE_NOMBRE_SCU = re.compile(r"^(.*?[A-Z\]\)])\s*([0-9OIlL,.][0-9OIlL,.]*\s*SCU)$")


def compacto(t):
    return re.sub(r"[^A-Z]", "", t.upper())


def a_numero(t):
    t = t.translate(str.maketrans("OoIlL", "00111")).replace(" ", "")
    t = re.sub(r"[.,](?=\d{3}(\D|$))", "", t)  # separadores de miles
    try:
        return float(t.replace(",", "."))
    except ValueError:
        return None


def estado_de(t):
    c = compacto(t)
    for clave, v in ESTADOS:
        if clave in c:
            return v
    return None


def ocr_tokens(ruta):
    img = np.array(Image.open(ruta).convert("RGB"))
    res, _ = RapidOCR()(img)
    toks = []
    for box, txt, sc in res or []:
        xs = [p[0] for p in box]; ys = [p[1] for p in box]
        toks.append({"t": txt.strip(), "x0": min(xs), "x1": max(xs), "y": (min(ys) + max(ys)) / 2,
                     "h": max(ys) - min(ys), "sc": float(sc)})
    return sorted(toks, key=lambda k: (k["y"], k["x0"]))


def leer_captura(ruta):
    toks = ocr_tokens(ruta)
    ancla = next((k for k in toks if "SHOPINVENTORY" in compacto(k["t"])), None)
    if not ancla:
        raise SystemExit("No encuentro el panel SHOP INVENTORY en la captura.")
    x_panel = ancla["x0"] - 40

    # Ubicación del inventario (lo que aparece bajo YOUR INVENTORIES)
    ubic = None
    inv = next((k for k in toks if re.search(r"YOUR.?INVENTOR", compacto(k["t"]))), None)
    if inv:
        cand = [k for k in toks if 0 < k["y"] - inv["y"] < 90 and abs(k["x0"] - inv["x0"]) < 80]
        if cand and "SELECTLOCATION" not in compacto(cand[0]["t"]):
            ubic = cand[0]["t"]

    panel = [k for k in toks if k["x0"] >= x_panel and k["y"] > ancla["y"] + 20]
    # Sin cabecera visible (lista desplazada), se deduce por el formato de las filas:
    # en compra (BUY) cada fila lleva "SHOP QUANTITY"; en venta (LOCAL MARKET VALUE) no.
    formato = "buy" if any("SHOPQUANTITY" in compacto(k["t"]) for k in panel) else "sell"
    filas, lado, actual = [], formato, None
    x_estado = min((k["x0"] for k in panel if estado_de(k["t"])), default=None)

    numeros = []  # (token, tipo, valor) se asignan a filas en una segunda pasada
    for k in panel:
        t, c = k["t"], compacto(k["t"])
        if c in CABECERAS:
            lado = CABECERAS[c]; actual = None; continue
        if any(e in c for e in ETIQUETAS) or c in ("BUY", "SELL", "MAX"):
            continue
        est = estado_de(t)
        if est:
            if actual is not None and actual["estado"] is None:
                actual["estado"] = est
            continue
        m = RE_PRECIO.search(t)
        if m:
            numeros.append((k, "precio", a_numero(m.group(1)))); continue
        m = RE_SCU.search(t)
        if m and not RE_NOMBRE_SCU.match(t):
            numeros.append((k, "scu", a_numero(m.group(1)))); continue
        es_col_nombre = x_estado is None or abs(k["x0"] - x_estado) < 70
        if not es_col_nombre or len(c) < 2 or re.search(r"[a-z]", t):  # nombres siempre en mayúsculas
            continue
        scu_pegado = None
        m = RE_NOMBRE_SCU.match(t)
        if m:
            t, scu_pegado = m.group(1), a_numero(m.group(2)[:-3].strip(",. "))
        t = re.sub(r"^\[!\]\s*", "", t).strip()
        if actual is None or actual["estado"] is not None:
            actual = {"nombre": t, "lado": lado, "estado": None, "scu": scu_pegado, "precio": None,
                      "y0": k["y"], "dudoso": m is not None}
            filas.append(actual)
        else:
            actual["nombre"] += " " + t
            if scu_pegado is not None:
                actual["scu"] = scu_pegado; actual["dudoso"] = True
    for k, tipo, valor in numeros:
        f = fila_para(filas, k)
        if f and f[tipo] is None:
            f[tipo] = valor
    for f in filas:
        f["nombre"] = re.sub(r"\s*-\s*", " - ", f["nombre"]).replace("  ", " ").strip(" -")
        f.pop("y0", None)
    return {"ubicacion": ubic, "filas": [f for f in filas if f["precio"] is not None or f["estado"] is not None]}


def fila_para(filas, k):
    cand = [f for f in filas if f["y0"] <= k["y"] + 40]
    return cand[-1] if cand else None


def catalogo():
    if CACHE.exists() and time.time() - CACHE.stat().st_mtime < 86400:
        return json.loads(CACHE.read_text(encoding="utf-8"))
    try:
        sys.path.insert(0, str(AQUI))
        from uex_prueba import llamar
        r = llamar("commodities")
        if r.get("status") == "ok":
            datos = [{"id": c["id"], "name": c["name"]} for c in r["data"]]
            CACHE.write_text(json.dumps(datos), encoding="utf-8")
            return datos
    except Exception as e:
        print(f"(No pude descargar el catálogo: {e})")
    return json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else []


def emparejar(nombre, cat):
    nombres = {c["name"].upper(): c for c in cat}
    m = difflib.get_close_matches(nombre.upper(), list(nombres), n=1, cutoff=0.75)
    return nombres[m[0]] if m else None


def main():
    p = argparse.ArgumentParser()
    p.add_argument("captura")
    p.add_argument("--terminal", type=int, help="ID del terminal en UEX")
    p.add_argument("--enviar", action="store_true")
    p.add_argument("--real", action="store_true")
    a = p.parse_args()

    r = leer_captura(a.captura)
    cat = catalogo()
    print(f"Ubicación leída: {r['ubicacion'] or '(no seleccionada)'}\n")
    print(f"{'lado':<5} {'nombre leído':<32} {'UEX':<28} {'estado':>6} {'SCU':>8} {'precio':>10}")
    filas_ok = []
    for f in r["filas"]:
        c = emparejar(f["nombre"], cat) if cat else None
        f["id_commodity"] = c["id"] if c else None
        uex = f"{c['id']} {c['name']}" if c else "¿?"
        print(f"{f['lado']:<5} {f['nombre'][:32]:<32} {uex[:28]:<28} {f['estado'] or '-':>6} "
              f"{'-' if f['scu'] is None else int(f['scu']):>8} {'-' if f['precio'] is None else f['precio']:>10}{'  <- revisar SCU' if f.get('dudoso') else ''}")
        if c and f["precio"] is not None:
            filas_ok.append(f)

    if not a.enviar:
        return
    if not a.terminal:
        sys.exit("\nPara enviar indica --terminal <ID>.")
    sys.path.insert(0, str(AQUI))
    from uex_prueba import cargar_config, llamar
    import base64
    precios = []
    for f in filas_ok:
        s = f["lado"]
        fila = {"id_commodity": f["id_commodity"], f"price_{s}": f["precio"]}
        if f["scu"] is not None: fila[f"scu_{s}"] = int(f["scu"])
        if f["estado"]: fila[f"status_{s}"] = f["estado"]
        precios.append(fila)
    body = {"id_terminal": a.terminal, "type": "commodity", "is_production": 1 if a.real else 0,
            "prices": precios, "details": "Overlay SC (OCR)",
            "screenshot": base64.b64encode(Path(a.captura).read_bytes()).decode("ascii")}
    resp = llamar("data_submit", body=body, cfg=cargar_config())
    print("\nRespuesta de UEX:\n" + json.dumps(resp, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
