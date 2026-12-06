"""Lectura OCR de los terminales de commodities de Star Citizen.

Lee el panel SHOP INVENTORY de una captura: pestaña BUY (IN STOCK) o LOCAL MARKET VALUE
(SELLABLE CARGO / IN DEMAND). Por cada fila: nombre, estado de inventario (1-7), SCU y precio.
Compra o venta se deduce por el formato: en compra cada fila lleva "SHOP QUANTITY".
"""
from __future__ import annotations

import difflib
import re

import numpy as np
from PIL import Image
from rapidocr_onnxruntime import RapidOCR


class LecturaError(Exception):
    pass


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


_motor = None


def motor():
    """El motor de OCR tarda en cargar: se crea una sola vez."""
    global _motor
    if _motor is None:
        _motor = RapidOCR()
    return _motor


def ocr_tokens(imagen):
    im = imagen if isinstance(imagen, Image.Image) else Image.open(imagen)
    res, _ = motor()(np.array(im.convert("RGB")))
    toks = []
    for box, txt, sc in res or []:
        xs = [p[0] for p in box]; ys = [p[1] for p in box]
        toks.append({"t": txt.strip(), "x0": min(xs), "x1": max(xs), "y": (min(ys) + max(ys)) / 2,
                     "h": max(ys) - min(ys), "sc": float(sc)})
    return sorted(toks, key=lambda k: (k["y"], k["x0"]))


def leer_captura(imagen):
    """Lee el panel SHOP INVENTORY. Devuelve {"ubicacion", "filas": [...]}."""
    toks = ocr_tokens(imagen)
    ancla = next((k for k in toks if "SHOPINVENTORY" in compacto(k["t"])), None)
    if not ancla:
        raise LecturaError("No encuentro el panel SHOP INVENTORY en la captura.")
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


def emparejar(nombre: str, catalogo: list, minimo: float = 0.75):
    """Busca en el catálogo de UEX el commodity más parecido al nombre leído."""
    nombres = {c["name"].upper(): c for c in catalogo}
    m = difflib.get_close_matches(nombre.upper(), list(nombres), n=1, cutoff=minimo)
    return nombres[m[0]] if m else None
