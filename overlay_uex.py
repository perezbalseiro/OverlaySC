"""Overlay para enviar precios de terminales de Star Citizen a UEX.

Requisitos:  pip install rapidocr_onnxruntime pillow keyboard
Uso:         python overlay_uex.py
             Juega en modo "Borderless" (ventana sin bordes) para que el overlay se vea encima.
             F9 = capturar el terminal.  Puedes capturar varias veces (desplazando la lista):
             las filas se acumulan. Revisa, corrige (doble clic en una celda) y envía.
"""
import base64
import json
import queue
import sys
import threading
import time
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import ttk, messagebox

from PIL import ImageGrab

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from uex_prueba import cargar_config, llamar  # noqa: E402
from leer_terminal import leer_captura, catalogo, emparejar  # noqa: E402

VERSION = "0.6.0"
TECLA = "f9"
CAPTURAS = AQUI / "capturas"
CACHE_TERM = AQUI / "terminals_cache.json"
COLUMNAS = ("enviar", "lado", "leido", "uex", "estado", "scu", "precio")
TITULOS = ("✓", "Lado", "Leído", "UEX (id nombre)", "Estado 1-7", "SCU", "Precio/SCU")
ANCHOS = (30, 45, 190, 190, 75, 70, 90)


def terminales():
    if CACHE_TERM.exists() and time.time() - CACHE_TERM.stat().st_mtime < 86400:
        return json.loads(CACHE_TERM.read_text(encoding="utf-8"))
    r = llamar("terminals", {"type": "commodity"})
    if r.get("status") != "ok":
        return json.loads(CACHE_TERM.read_text(encoding="utf-8")) if CACHE_TERM.exists() else []
    datos = [{"id": t["id"], "name": t.get("name") or "", "lugar": " ".join(
        str(t.get(c) or "") for c in ("space_station_name", "city_name", "outpost_name", "planet_name",
                                      "moon_name", "star_system_name"))} for t in r["data"]]
    CACHE_TERM.write_text(json.dumps(datos), encoding="utf-8")
    return datos


class Overlay:
    def __init__(self):
        self.cfg = cargar_config()
        self.cola = queue.Queue()
        self.capturas = []
        self.cat = catalogo()
        self.terms = terminales()

        self.root = tk.Tk()
        self.root.title(f"Overlay SC · UEX  v{VERSION}")
        self.root.attributes("-topmost", True)
        self.root.attributes("-alpha", 0.92)
        self.root.geometry("820x460+40+40")

        top = ttk.Frame(self.root, padding=6); top.pack(fill="x")
        ttk.Label(top, text="Terminal:").pack(side="left")
        self.term_var = tk.StringVar()
        self.term_entry = ttk.Entry(top, textvariable=self.term_var, width=60)
        self.term_entry.pack(side="left", padx=4)
        self.term_entry.bind("<KeyRelease>", self.tecla_buscador)
        self.term_entry.bind("<Return>", lambda e: self.elegir_sugerencia(0))
        self.term_entry.bind("<Down>", lambda e: self.ir_a_sugerencias())
        self.term_entry.bind("<Escape>", lambda e: self.ocultar_sugerencias())
        # lista de sugerencias (aparece al escribir)
        self.sug_frame = ttk.Frame(self.root, padding=(6, 0))
        self.sug = tk.Listbox(self.sug_frame, height=7, activestyle="dotbox", font=("Segoe UI", 10))
        self.sug.pack(fill="x")
        self.sug.bind("<Return>", lambda e: self.elegir_sugerencia(None))
        self.sug.bind("<Double-1>", lambda e: self.elegir_sugerencia(None))
        self.sug.bind("<Escape>", lambda e: (self.ocultar_sugerencias(), self.term_entry.focus()))
        self.sugerencias = []
        self.top = top
        ttk.Button(top, text=f"Capturar ({TECLA.upper()})", command=self.pedir_captura).pack(side="left", padx=4)
        ttk.Button(top, text="Limpiar", command=self.limpiar).pack(side="left")

        self.contador = tk.Label(self.root, font=("Segoe UI", 16, "bold"), fg="#1a7f37", anchor="w", padx=8)
        self.contador.pack(fill="x")
        self.actualizar_contador(0)

        self.tabla = ttk.Treeview(self.root, columns=COLUMNAS, show="headings", height=14)
        for c, t, w in zip(COLUMNAS, TITULOS, ANCHOS):
            self.tabla.heading(c, text=t); self.tabla.column(c, width=w, anchor="w")
        self.tabla.pack(fill="both", expand=True, padx=6)
        self.tabla.bind("<Double-1>", self.editar)
        self.tabla.tag_configure("dudosa", background="#fff1c2")
        self.tabla.tag_configure("fuera", foreground="#999999")

        abajo = ttk.Frame(self.root, padding=6); abajo.pack(fill="x")
        self.estado = tk.StringVar(value=f"Listo. Abre un terminal y pulsa {TECLA.upper()}.")
        ttk.Label(abajo, textvariable=self.estado).pack(side="left")
        ttk.Button(abajo, text="Enviar REAL", command=lambda: self.enviar(True)).pack(side="right")
        ttk.Button(abajo, text="Enviar prueba", command=lambda: self.enviar(False)).pack(side="right", padx=4)

        try:
            import keyboard
            keyboard.add_hotkey(TECLA, lambda: self.cola.put(("capturar", None)))
        except Exception as e:
            self.estado.set(f"Sin tecla global ({e}). Usa el botón Capturar.")
        self.root.after(100, self.atender_cola)

    # --- terminales ---
    @staticmethod
    def etiqueta(x):
        lugar = " ".join(x["lugar"].split())
        return f"{x['id']} - {x['name']} · {lugar}"

    def buscar_terminales(self, texto):
        """Todas las palabras escritas deben aparecer (en cualquier orden) en nombre o ubicación."""
        palabras = texto.lower().split()
        if not palabras:
            return []
        res = []
        for x in self.terms:
            nombre, lugar = x["name"].lower(), x["lugar"].lower()
            todo = nombre + " " + lugar
            if all(p in todo for p in palabras):
                # primero los que empiezan por lo escrito, luego los que lo tienen en el nombre
                orden = (0 if nombre.startswith(palabras[0]) else 1 if palabras[0] in nombre else 2, nombre)
                res.append((orden, x))
        return [x for _, x in sorted(res, key=lambda t: t[0])][:60]

    def tecla_buscador(self, ev):
        if ev.keysym in ("Return", "Down", "Up", "Escape", "Tab"):
            return
        self.mostrar_sugerencias(self.term_var.get())

    def mostrar_sugerencias(self, texto):
        if " - " in texto and texto.split(" - ")[0].isdigit():  # ya elegido
            return self.ocultar_sugerencias()
        self.sugerencias = self.buscar_terminales(texto)
        self.sug.delete(0, "end")
        for x in self.sugerencias:
            self.sug.insert("end", self.etiqueta(x))
        if self.sugerencias:
            self.sug.selection_clear(0, "end"); self.sug.selection_set(0)
            self.sug.config(height=min(7, len(self.sugerencias)))
            if not self.sug_frame.winfo_ismapped():
                self.sug_frame.pack(after=self.top, fill="x")
        else:
            self.ocultar_sugerencias()

    def ir_a_sugerencias(self):
        if self.sugerencias:
            self.sug.focus_set(); self.sug.selection_clear(0, "end")
            self.sug.selection_set(0); self.sug.activate(0)

    def elegir_sugerencia(self, idx):
        if idx is None:
            sel = self.sug.curselection()
            idx = sel[0] if sel else 0
        if 0 <= idx < len(self.sugerencias):
            self.term_var.set(self.etiqueta(self.sugerencias[idx]))
            self.estado.set(f"Terminal elegido: {self.sugerencias[idx]['name']}")
        self.ocultar_sugerencias()
        self.term_entry.icursor("end")

    def ocultar_sugerencias(self):
        if self.sug_frame.winfo_ismapped():
            self.sug_frame.pack_forget()

    def id_terminal(self):
        v = self.term_var.get().split(" - ")[0].strip()
        return int(v) if v.isdigit() else None

    # --- captura ---
    def pedir_captura(self):
        self.cola.put(("capturar", None))

    def atender_cola(self):
        try:
            while True:
                tipo, dato = self.cola.get_nowait()
                if tipo == "capturar":
                    self.capturar()
                elif tipo == "resultado":
                    self.mostrar(*dato)
                elif tipo == "error":
                    self.estado.set(dato)
                    self.contador.config(bg="#f8d7da")
                    self.root.after(900, lambda: self.contador.config(bg=self.root.cget("bg")))
                elif tipo == "respuesta":
                    self.respuesta(*dato)
        except queue.Empty:
            pass
        self.root.after(100, self.atender_cola)

    def capturar(self):
        self.estado.set("Capturando y leyendo…")
        self.root.withdraw()  # que el overlay no salga en la captura
        self.root.after(150, self._capturar_ya)

    def _capturar_ya(self):
        CAPTURAS.mkdir(exist_ok=True)
        ruta = CAPTURAS / f"terminal_{datetime.now():%Y%m%d_%H%M%S}.png"
        ImageGrab.grab(all_screens=False).save(ruta)
        self.root.deiconify(); self.root.attributes("-topmost", True)

        def trabajo():
            try:
                r = leer_captura(ruta)
                self.cola.put(("resultado", (ruta, r)))
            except BaseException as e:  # leer_captura usa SystemExit si no encuentra el panel
                self.cola.put(("error", f"No se pudo leer: {e}"))
        threading.Thread(target=trabajo, daemon=True).start()

    def mostrar(self, ruta, r):
        self.capturas.append(ruta)
        existentes = {(self.tabla.set(i, "lado"), self.tabla.set(i, "leido")) for i in self.tabla.get_children()}
        nuevas = 0
        for f in r["filas"]:
            if (f["lado"], f["nombre"]) in existentes:
                continue
            c = emparejar(f["nombre"], self.cat) if self.cat else None
            vals = ("✓" if c and f["precio"] is not None else "", f["lado"], f["nombre"],
                    f"{c['id']} {c['name']}" if c else "", f["estado"] or "",
                    "" if f["scu"] is None else int(f["scu"]),
                    "" if f["precio"] is None else f["precio"])
            self.tabla.insert("", "end", values=vals, tags=("dudosa",) if f.get("dudoso") or not c else ())
            nuevas += 1
        if r["ubicacion"] and not self.term_var.get():  # sugiere los terminales de esa ubicación
            self.term_var.set(r["ubicacion"])
            self.mostrar_sugerencias(r["ubicacion"])
        self.actualizar_contador(nuevas)
        self.estado.set(f"{nuevas} filas nuevas · ubicación: {r['ubicacion'] or '¿?'} · "
                        f"amarillo = revisar · doble clic para editar")

    def actualizar_contador(self, nuevas):
        filas = self.tabla.get_children() if hasattr(self, "tabla") else ()
        compra = sum(1 for i in filas if self.tabla.set(i, "lado") == "buy")
        venta = len(filas) - compra
        marcadas = sum(1 for i in filas if self.tabla.set(i, "enviar"))
        extra = f"   (+{nuevas} en la última)" if self.capturas else ""
        self.contador.config(text=f"Referencias: {len(filas)}   ·   compra {compra} / venta {venta}   ·   "
                                  f"listas para enviar {marcadas}   ·   capturas {len(self.capturas)}{extra}")
        if nuevas:  # destello para ver que ha subido
            self.contador.config(bg="#d7f5dd")
            self.root.after(700, lambda: self.contador.config(bg=self.root.cget("bg")))

    def limpiar(self):
        self.tabla.delete(*self.tabla.get_children())
        self.capturas.clear()
        self.actualizar_contador(0)
        self.estado.set("Tabla vacía.")

    # --- edición ---
    def editar(self, ev):
        item = self.tabla.identify_row(ev.y); col = self.tabla.identify_column(ev.x)
        if not item:
            return
        nombre_col = COLUMNAS[int(col[1:]) - 1]
        if nombre_col == "enviar":
            self.tabla.set(item, "enviar", "" if self.tabla.set(item, "enviar") else "✓")
            self.actualizar_contador(0); return
        if nombre_col == "leido":
            return
        x, y, w, h = self.tabla.bbox(item, col)
        e = ttk.Entry(self.tabla); e.place(x=x, y=y, width=w, height=h)
        e.insert(0, self.tabla.set(item, nombre_col)); e.focus()

        def guardar(_=None):
            v = e.get().strip()
            if nombre_col == "uex" and v and not v.split()[0].isdigit():
                c = emparejar(v, self.cat)
                v = f"{c['id']} {c['name']}" if c else v
            self.tabla.set(item, nombre_col, v); e.destroy()
        e.bind("<Return>", guardar); e.bind("<FocusOut>", guardar)

    # --- envío ---
    def enviar(self, real):
        idt = self.id_terminal()
        if not idt:
            messagebox.showwarning("UEX", "Elige el terminal en la lista de arriba."); return
        precios, errores = [], []
        for i in self.tabla.get_children():
            v = self.tabla.set
            if not v(i, "enviar"):
                continue
            try:
                idc = int(v(i, "uex").split()[0]); lado = v(i, "lado")
                fila = {"id_commodity": idc, f"price_{lado}": float(v(i, "precio"))}
                if v(i, "scu") != "": fila[f"scu_{lado}"] = int(float(v(i, "scu")))
                if v(i, "estado") != "": fila[f"status_{lado}"] = int(v(i, "estado"))
                precios.append(fila)
            except (ValueError, IndexError):
                errores.append(v(i, "leido"))
        if errores:
            messagebox.showwarning("UEX", "Corrige o desmarca estas filas:\n" + "\n".join(errores)); return
        if not precios:
            messagebox.showwarning("UEX", "No hay filas marcadas."); return
        if real and not messagebox.askyesno("UEX", f"¿Enviar {len(precios)} filas REALES al terminal {idt}?"):
            return
        body = {"id_terminal": idt, "type": "commodity", "is_production": 1 if real else 0,
                "prices": precios, "details": "Overlay SC"}
        if self.capturas:
            body["screenshot"] = base64.b64encode(self.capturas[-1].read_bytes()).decode("ascii")
        self.estado.set("Enviando…")
        threading.Thread(target=lambda: self.cola.put(
            ("respuesta", (real, llamar("data_submit", body=body, cfg=self.cfg)))), daemon=True).start()

    def respuesta(self, real, r):
        if r.get("status") == "ok":
            n = len(r.get("data", {}).get("ids_reports", []))
            self.estado.set(f"{'REAL' if real else 'Prueba'} OK: {n} filas aceptadas por UEX.")
            if real:
                self.limpiar()
        else:
            self.estado.set(f"Error de UEX: {r.get('message') or r.get('status')}")
            messagebox.showerror("UEX", json.dumps(r, indent=2, ensure_ascii=False)[:1500])

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    Overlay().run()
