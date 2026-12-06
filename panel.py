"""Ventana principal de OverlaySC.

- Menú: Configuración, Changelog, Buscar actualizaciones y Salir.
- Tecla de captura (F9 por defecto): captura la pantalla, lee el terminal con OCR y añade las filas.
- Buscador predictivo de terminales, tabla editable y envío de prueba o real a UEX.
"""
from __future__ import annotations

import base64
import io
import logging
import os
import queue
import sys
import threading
import tkinter as tk
import webbrowser
from datetime import datetime
from tkinter import messagebox, ttk

from PIL import ImageGrab

import ajustes
import uex
import updater
from appdir import CAPTURAS_DIR, DATA_DIR, FROZEN, LOG_PATH, RES_DIR
from changelog import VERSION, as_text as changelog_text

log = logging.getLogger("overlaysc")
COLUMNAS = ("enviar", "lado", "leido", "uex", "estado", "scu", "precio")
TITULOS = ("✓", "Lado", "Leído", "UEX (id nombre)", "Estado 1-7", "SCU", "Precio/SCU")
ANCHOS = (30, 45, 190, 190, 75, 70, 90)


class Panel(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"OverlaySC v{VERSION} · UEX")
        try:
            self.iconbitmap(os.path.join(RES_DIR, "OverlaySC.ico"))
        except tk.TclError:
            pass
        self.geometry(ajustes.read_env().get("OVERLAY_GEOMETRY", "860x500+40+40"))
        self.minsize(640, 320)
        self.cola: queue.Queue = queue.Queue()
        self.capturas: list = []          # imágenes que aportaron filas (la última se adjunta)
        self.cat: list = []
        self.terms: list = []
        self.sugerencias: list = []
        self.config_win: tk.Toplevel | None = None
        self.hotkey_handle = None
        self.leyendo = False

        menubar = tk.Menu(self)
        menubar.add_command(label="Configuración", command=self.open_config)
        menubar.add_command(label="Changelog", command=self.open_changelog)
        menubar.add_command(label="Buscar actualizaciones", command=lambda: self.check_updates(manual=True))
        menubar.add_command(label="Salir", command=self.on_close)
        self.config(menu=menubar)

        self._build_toolbar()
        self._build_tabla()
        self._build_abajo()
        self.aplicar_ajustes()

        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.after(100, self._atender_cola)
        if ajustes.migrate_config_json():
            log.info("Claves importadas de config.json")
        threading.Thread(target=self._cargar_catalogos, daemon=True).start()
        if not ajustes.get("UEX_APP_TOKEN") or not ajustes.get("UEX_SECRET_KEY"):
            self.after(300, self.open_config)
        if FROZEN and ajustes.get("UPDATE_CHECK"):
            self.after(1500, self.check_updates)

    # ------------------------------------------------------------ interfaz
    def _build_toolbar(self):
        top = self.top = ttk.Frame(self, padding=6)
        top.pack(fill="x")
        ttk.Label(top, text="Terminal:").pack(side="left")
        self.term_var = tk.StringVar()
        self.term_entry = ttk.Entry(top, textvariable=self.term_var, width=60)
        self.term_entry.pack(side="left", padx=4)
        self.term_entry.bind("<KeyRelease>", self._tecla_buscador)
        self.term_entry.bind("<Return>", lambda e: self.elegir_sugerencia(0))
        self.term_entry.bind("<Down>", lambda e: self._ir_a_sugerencias())
        self.term_entry.bind("<Escape>", lambda e: self._ocultar_sugerencias())
        self.btn_capturar = ttk.Button(top, command=self.pedir_captura)
        self.btn_capturar.pack(side="left", padx=4)
        ttk.Button(top, text="Limpiar", command=self.limpiar).pack(side="left")
        # sugerencias del buscador (aparecen al escribir)
        self.sug_frame = ttk.Frame(self, padding=(6, 0))
        self.sug = tk.Listbox(self.sug_frame, height=7, activestyle="dotbox", font=("Segoe UI", 10))
        self.sug.pack(fill="x")
        self.sug.bind("<Return>", lambda e: self.elegir_sugerencia(None))
        self.sug.bind("<Double-1>", lambda e: self.elegir_sugerencia(None))
        self.sug.bind("<Escape>", lambda e: (self._ocultar_sugerencias(), self.term_entry.focus()))
        self.contador = tk.Label(self, font=("Segoe UI", 16, "bold"), fg="#1a7f37", anchor="w", padx=8)
        self.contador.pack(fill="x")

    def _build_tabla(self):
        frame = ttk.Frame(self)
        frame.pack(fill="both", expand=True, padx=6)
        self.tabla = ttk.Treeview(frame, columns=COLUMNAS, show="headings", height=14)
        for c, t, w in zip(COLUMNAS, TITULOS, ANCHOS):
            self.tabla.heading(c, text=t)
            self.tabla.column(c, width=w, anchor="w")
        sb = ttk.Scrollbar(frame, command=self.tabla.yview)
        self.tabla.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tabla.pack(fill="both", expand=True)
        self.tabla.bind("<Double-1>", self.editar)
        self.tabla.tag_configure("dudosa", background="#fff1c2")
        self.actualizar_contador(0)

    def _build_abajo(self):
        abajo = ttk.Frame(self, padding=6)
        abajo.pack(fill="x")
        self.estado = tk.StringVar()
        ttk.Label(abajo, textvariable=self.estado).pack(side="left")
        ttk.Button(abajo, text="Enviar REAL", command=lambda: self.enviar(True)).pack(side="right")
        ttk.Button(abajo, text="Enviar prueba", command=lambda: self.enviar(False)).pack(side="right", padx=4)

    def aplicar_ajustes(self):
        """Aplica lo que se puede cambiar sin reiniciar: ventana y tecla."""
        self.attributes("-topmost", ajustes.get("OVERLAY_TOPMOST"))
        self.attributes("-alpha", ajustes.get("OVERLAY_ALPHA"))
        tecla = ajustes.get("HOTKEY") or "f9"
        self.btn_capturar.config(text=f"Capturar ({tecla.upper()})")
        try:
            import keyboard
            if self.hotkey_handle is not None:
                keyboard.remove_hotkey(self.hotkey_handle)
            self.hotkey_handle = keyboard.add_hotkey(tecla, lambda: self.cola.put(("capturar", None)))
            self.estado.set(f"Listo. Abre un terminal y pulsa {tecla.upper()}.")
        except Exception as e:  # tecla no válida o sin permisos
            self.hotkey_handle = None
            self.estado.set(f"Tecla «{tecla}» no disponible ({e}). Usa el botón Capturar.")

    # ------------------------------------------------------------ datos de UEX
    def _cargar_catalogos(self):
        cat, terms = uex.commodities(), uex.terminales()
        self.cola.put(("catalogos", (cat, terms)))

    # ------------------------------------------------------------ buscador de terminales
    @staticmethod
    def etiqueta(x):
        return f"{x['id']} - {x['name']} · {' '.join(x['lugar'].split())}"

    def buscar_terminales(self, texto):
        """Todas las palabras escritas deben aparecer (en cualquier orden) en nombre o ubicación."""
        palabras = texto.lower().split()
        if not palabras:
            return []
        res = []
        for x in self.terms:
            nombre, lugar = x["name"].lower(), x["lugar"].lower()
            if all(p in nombre + " " + lugar for p in palabras):
                orden = (0 if nombre.startswith(palabras[0]) else 1 if palabras[0] in nombre else 2, nombre)
                res.append((orden, x))
        return [x for _, x in sorted(res, key=lambda t: t[0])][:60]

    def _tecla_buscador(self, ev):
        if ev.keysym not in ("Return", "Down", "Up", "Escape", "Tab"):
            self.mostrar_sugerencias(self.term_var.get())

    def mostrar_sugerencias(self, texto):
        if " - " in texto and texto.split(" - ")[0].isdigit():  # ya elegido
            return self._ocultar_sugerencias()
        self.sugerencias = self.buscar_terminales(texto)
        self.sug.delete(0, "end")
        for x in self.sugerencias:
            self.sug.insert("end", self.etiqueta(x))
        if not self.sugerencias:
            return self._ocultar_sugerencias()
        self.sug.selection_clear(0, "end")
        self.sug.selection_set(0)
        self.sug.config(height=min(7, len(self.sugerencias)))
        if not self.sug_frame.winfo_ismapped():
            self.sug_frame.pack(after=self.top, fill="x")

    def _ir_a_sugerencias(self):
        if self.sugerencias:
            self.sug.focus_set()
            self.sug.selection_clear(0, "end")
            self.sug.selection_set(0)
            self.sug.activate(0)

    def elegir_sugerencia(self, idx):
        if idx is None:
            sel = self.sug.curselection()
            idx = sel[0] if sel else 0
        if 0 <= idx < len(self.sugerencias):
            self.term_var.set(self.etiqueta(self.sugerencias[idx]))
            self.estado.set(f"Terminal elegido: {self.sugerencias[idx]['name']}")
        self._ocultar_sugerencias()
        self.term_entry.icursor("end")

    def _ocultar_sugerencias(self):
        if self.sug_frame.winfo_ismapped():
            self.sug_frame.pack_forget()

    def id_terminal(self):
        v = self.term_var.get().split(" - ")[0].strip()
        return int(v) if v.isdigit() else None

    # ------------------------------------------------------------ captura y lectura
    def pedir_captura(self):
        self.cola.put(("capturar", None))

    def _atender_cola(self):
        try:
            while True:
                tipo, dato = self.cola.get_nowait()
                if tipo == "capturar":
                    self.capturar()
                elif tipo == "resultado":
                    self.mostrar(*dato)
                elif tipo == "error":
                    self.leyendo = False
                    self.estado.set(dato)
                    self._destello("#f8d7da")
                elif tipo == "respuesta":
                    self.respuesta(*dato)
                elif tipo == "catalogos":
                    self.cat, self.terms = dato
                    if not self.terms:
                        self.estado.set("No se pudieron cargar los terminales de UEX (¿sin conexión?).")
        except queue.Empty:
            pass
        self.after(100, self._atender_cola)

    def capturar(self):
        if self.leyendo:
            return
        self.leyendo = True
        self.estado.set("Capturando y leyendo…")
        self.withdraw()  # que el overlay no salga en la captura
        self.after(int(ajustes.get("CAPTURE_DELAY_MS")), self._capturar_ya)

    def _capturar_ya(self):
        try:
            img = ImageGrab.grab(all_screens=ajustes.get("CAPTURE_ALL_SCREENS"))
        finally:
            self.deiconify()
            self.attributes("-topmost", ajustes.get("OVERLAY_TOPMOST"))

        def trabajo():
            try:
                import ocr  # se carga al primer uso: el motor de OCR tarda unos segundos
                self.cola.put(("resultado", (img, ocr.leer_captura(img))))
            except Exception as e:
                log.exception("Error leyendo la captura")
                self.cola.put(("error", f"No se pudo leer: {e}"))
        threading.Thread(target=trabajo, daemon=True).start()

    def mostrar(self, img, r):
        import ocr
        self.leyendo = False
        existentes = {(self.tabla.set(i, "lado"), self.tabla.set(i, "leido")) for i in self.tabla.get_children()}
        minimo = ajustes.get("MATCH_CUTOFF")
        nuevas = 0
        for f in r["filas"]:
            if (f["lado"], f["nombre"]) in existentes:
                continue
            c = ocr.emparejar(f["nombre"], self.cat, minimo) if self.cat else None
            vals = ("✓" if c and f["precio"] is not None else "", f["lado"], f["nombre"],
                    f"{c['id']} {c['name']}" if c else "", f["estado"] or "",
                    "" if f["scu"] is None else int(f["scu"]),
                    "" if f["precio"] is None else f["precio"])
            self.tabla.insert("", "end", values=vals, tags=("dudosa",) if f.get("dudoso") or not c else ())
            nuevas += 1
        if nuevas:
            self.capturas.append(img)
            if ajustes.get("SAVE_CAPTURES"):
                os.makedirs(CAPTURAS_DIR, exist_ok=True)
                img.save(os.path.join(CAPTURAS_DIR, f"terminal_{datetime.now():%Y%m%d_%H%M%S}.png"))
        if r["ubicacion"] and not self.term_var.get():  # sugiere los terminales de esa ubicación
            self.term_var.set(r["ubicacion"])
            self.mostrar_sugerencias(r["ubicacion"])
        self.actualizar_contador(nuevas)
        self.estado.set(f"{nuevas} filas nuevas · ubicación: {r['ubicacion'] or '¿?'} · "
                        f"amarillo = revisar · doble clic para editar")

    def actualizar_contador(self, nuevas):
        filas = self.tabla.get_children()
        compra = sum(1 for i in filas if self.tabla.set(i, "lado") == "buy")
        marcadas = sum(1 for i in filas if self.tabla.set(i, "enviar"))
        extra = f"   (+{nuevas} en la última)" if self.capturas else ""
        self.contador.config(text=f"Referencias: {len(filas)}   ·   compra {compra} / venta {len(filas) - compra}"
                                  f"   ·   listas para enviar {marcadas}   ·   capturas {len(self.capturas)}{extra}")
        if nuevas:
            self._destello("#d7f5dd")

    def _destello(self, color):
        self.contador.config(bg=color)
        self.after(800, lambda: self.contador.config(bg=self.cget("bg")))

    def limpiar(self):
        self.tabla.delete(*self.tabla.get_children())
        self.capturas.clear()
        self.actualizar_contador(0)
        self.estado.set("Tabla vacía.")

    # ------------------------------------------------------------ edición
    def editar(self, ev):
        item, col = self.tabla.identify_row(ev.y), self.tabla.identify_column(ev.x)
        if not item:
            return
        nombre_col = COLUMNAS[int(col[1:]) - 1]
        if nombre_col == "enviar":
            self.tabla.set(item, "enviar", "" if self.tabla.set(item, "enviar") else "✓")
            return self.actualizar_contador(0)
        if nombre_col == "leido":
            return
        x, y, w, h = self.tabla.bbox(item, col)
        e = ttk.Entry(self.tabla)
        e.place(x=x, y=y, width=w, height=h)
        e.insert(0, self.tabla.set(item, nombre_col))
        e.focus()

        def guardar(_=None):
            v = e.get().strip()
            if nombre_col == "uex" and v and not v.split()[0].isdigit():
                import ocr
                c = ocr.emparejar(v, self.cat, ajustes.get("MATCH_CUTOFF"))
                v = f"{c['id']} {c['name']}" if c else v
            self.tabla.set(item, nombre_col, v)
            e.destroy()
        e.bind("<Return>", guardar)
        e.bind("<FocusOut>", guardar)

    # ------------------------------------------------------------ envío
    def enviar(self, real):
        if not ajustes.get("UEX_APP_TOKEN") or not ajustes.get("UEX_SECRET_KEY"):
            messagebox.showwarning("Faltan las claves", "Pon tus claves de UEX en Configuración y guarda.")
            return self.open_config()
        idt = self.id_terminal()
        if not idt:
            return messagebox.showwarning("UEX", "Elige el terminal en el buscador de arriba.")
        precios, errores = [], []
        for i in self.tabla.get_children():
            v = self.tabla.set
            if not v(i, "enviar"):
                continue
            try:
                lado = v(i, "lado")
                fila = {"id_commodity": int(v(i, "uex").split()[0]), f"price_{lado}": float(v(i, "precio"))}
                if v(i, "scu") != "":
                    fila[f"scu_{lado}"] = int(float(v(i, "scu")))
                if v(i, "estado") != "":
                    fila[f"status_{lado}"] = int(v(i, "estado"))
                precios.append(fila)
            except (ValueError, IndexError):
                errores.append(v(i, "leido"))
        if errores:
            return messagebox.showwarning("UEX", "Corrige o desmarca estas filas:\n" + "\n".join(errores))
        if not precios:
            return messagebox.showwarning("UEX", "No hay filas marcadas.")
        if real and ajustes.get("CONFIRM_REAL") and not messagebox.askyesno(
                "UEX", f"¿Enviar {len(precios)} filas REALES al terminal {idt}?"):
            return
        body = {"id_terminal": idt, "type": "commodity", "is_production": 1 if real else 0,
                "prices": precios, "details": ajustes.get("REPORT_DETAILS")}
        if ajustes.get("GAME_VERSION"):
            body["game_version"] = ajustes.get("GAME_VERSION")
        if self.capturas and ajustes.get("ATTACH_SCREENSHOT"):
            buf = io.BytesIO()
            self.capturas[-1].convert("RGB").save(buf, "JPEG", quality=85)  # más ligera que PNG
            body["screenshot"] = base64.b64encode(buf.getvalue()).decode("ascii")
        self.estado.set("Enviando…")
        threading.Thread(target=lambda: self.cola.put(("respuesta", (real, uex.enviar(body)))),
                         daemon=True).start()

    def respuesta(self, real, r):
        if r.get("status") == "ok":
            n = len(r.get("data", {}).get("ids_reports", []))
            self.estado.set(f"{'REAL' if real else 'Prueba'} OK: {n} filas aceptadas por UEX.")
            log.info("Envío %s OK: %s filas", "real" if real else "de prueba", n)
            if real:
                self.limpiar()
        else:
            self.estado.set(f"Error de UEX: {r.get('message') or r.get('status')}")
            log.warning("Error de UEX: %s", r)
            messagebox.showerror("UEX", str(r)[:1500])

    # ------------------------------------------------------------ actualizaciones
    def check_updates(self, manual: bool = False):
        """Consulta GitHub en segundo plano para no bloquear la ventana."""
        if not FROZEN:
            if manual:
                messagebox.showinfo("Actualizaciones", "La actualización automática solo funciona en OverlaySC.exe.")
            return

        def work():
            try:
                info, err = updater.latest_release(), None
            except updater.UpdateError as e:
                info, err = None, str(e)
            self.after(0, lambda: self._updates_result(info, err, manual))

        threading.Thread(target=work, daemon=True).start()

    def _updates_result(self, info, err, manual):
        if err:
            log.warning("No se pudo comprobar si hay actualizaciones: %s", err)
            if manual:
                messagebox.showwarning("Actualizaciones", f"No se pudo comprobar:\n{err}")
            return
        if not info or not updater.is_newer(info["version"], VERSION):
            if manual:
                messagebox.showinfo("Actualizaciones", f"Ya tienes la última versión (v{VERSION}).")
            return
        notes = info["notes"][:1200] or "(sin notas)"
        if not messagebox.askyesno(
                "Nueva versión disponible",
                f"Hay una versión nueva: v{info['version']} (tienes v{VERSION}).\n\n{notes}\n\n"
                "¿Descargarla e instalarla ahora? OverlaySC se reiniciará solo."):
            return
        self.estado.set("Descargando actualización…")
        new_exe = os.path.join(os.path.dirname(os.path.abspath(sys.executable)), "OverlaySC.new.exe")

        def progress(done, total):
            if total:
                self.after(0, lambda: self.estado.set(f"Descargando actualización… {done * 100 // total}%"))

        def work():
            try:
                updater.download(info["url"], new_exe, progress)
                self.after(0, lambda: self._install_update(new_exe))
            except updater.UpdateError as e:
                msg = str(e)
                self.after(0, lambda: messagebox.showerror("Actualización", msg))

        threading.Thread(target=work, daemon=True).start()

    def _install_update(self, new_exe: str):
        try:
            updater.install_and_restart(new_exe)
        except OSError as e:
            return messagebox.showerror("Actualización", f"No se pudo instalar: {e}")
        self.on_close()

    # ------------------------------------------------------------ changelog
    def open_changelog(self):
        """Historial de versiones."""
        win = tk.Toplevel(self)
        win.title(f"Changelog · OverlaySC v{VERSION}")
        win.transient(self)
        win.geometry("700x480")
        text = tk.Text(win, wrap="word", font=("Segoe UI", 10), padx=12, pady=10)
        sb = ttk.Scrollbar(win, command=text.yview)
        text.configure(yscrollcommand=sb.set)
        text.tag_configure("ver", font=("Segoe UI", 11, "bold"), spacing1=8)
        for line in changelog_text().splitlines():
            text.insert("end", line + "\n", "ver" if line.startswith("v") else "")
        text.configure(state="disabled")
        ttk.Button(win, text="Cerrar", command=win.destroy).pack(side="bottom", pady=6)
        sb.pack(side="right", fill="y")
        text.pack(fill="both", expand=True)
        win.bind("<Escape>", lambda _e: win.destroy())

    # ------------------------------------------------------------ configuración
    def open_config(self):
        """Ventana de configuración (se guarda en .env)."""
        if self.config_win and self.config_win.winfo_exists():
            return self.config_win.lift()
        win = self.config_win = tk.Toplevel(self)
        win.title("Configuración")
        win.transient(self)
        win.resizable(True, False)
        win.attributes("-topmost", True)
        self.vars = {}
        outer = ttk.Frame(win, padding=12)
        outer.pack(fill="both", expand=True)
        for row, (key, label, kind, default, help_) in enumerate(ajustes.FIELDS):
            ttk.Label(outer, text=label).grid(row=row, column=0, sticky="w", pady=3, padx=(0, 8))
            if kind == "bool":
                var = tk.BooleanVar()
                ttk.Checkbutton(outer, variable=var).grid(row=row, column=1, sticky="w")
            else:
                var = tk.StringVar()
                entry = ttk.Entry(outer, textvariable=var, width=40, show="•" if kind == "secret" else "")
                entry.grid(row=row, column=1, sticky="we", pady=3)
                if kind == "secret":
                    ttk.Button(outer, text="Mostrar", width=8,
                               command=lambda e=entry: e.configure(show="" if e.cget("show") else "•")
                               ).grid(row=row, column=2, padx=4)
            self.vars[key] = var
            if help_:
                ttk.Label(outer, text=help_, foreground="#666").grid(row=row, column=3, sticky="w", padx=6)
        outer.columnconfigure(1, weight=1)
        n = len(ajustes.FIELDS)
        for i, (texto, url) in enumerate((("Crear el token de aplicación en UEX (My Apps)", "https://uexcorp.space/api/apps"),
                                          ("Documentación de la API de UEX", "https://uexcorp.space/api"))):
            link = tk.Label(outer, text=texto, fg="#0b62c4", cursor="hand2", font=("Segoe UI", 9, "underline"))
            link.grid(row=n + i, column=0, columnspan=4, sticky="w", pady=(10 if i == 0 else 0, 0))
            link.bind("<Button-1>", lambda _e, u=url: webbrowser.open(u))
        btns = ttk.Frame(outer)
        btns.grid(row=n + 2, column=0, columnspan=4, sticky="we", pady=(14, 0))
        ttk.Label(btns, text="Los cambios se aplican al guardar.", foreground="#666").pack(side="left")
        ttk.Button(btns, text="Cancelar", command=win.destroy).pack(side="right")
        ttk.Button(btns, text="Guardar", command=self.save_config).pack(side="right", padx=6)
        win.bind("<Escape>", lambda _e: win.destroy())
        self.load_config()
        win.update_idletasks()  # centrar sobre la ventana principal
        x = self.winfo_rootx() + max(0, (self.winfo_width() - win.winfo_reqwidth()) // 2)
        y = self.winfo_rooty() + max(0, (self.winfo_height() - win.winfo_reqheight()) // 3)
        win.geometry(f"+{x}+{y}")
        win.grab_set()

    def load_config(self):
        env = ajustes.read_env()
        for key, _label, kind, default, _h in ajustes.FIELDS:
            val = env.get(key, default)
            if kind == "bool":
                self.vars[key].set(val.strip().lower() in ajustes.TRUE)
            else:
                self.vars[key].set(val)

    def save_config(self):
        values = {}
        for key, _label, kind, _d, _h in ajustes.FIELDS:
            v = self.vars[key].get()
            values[key] = ("true" if v else "false") if kind == "bool" else str(v).strip()
        for key, (lo, hi) in ajustes.NUMERIC.items():
            try:
                num = float(values[key].replace(",", "."))
            except ValueError:
                return messagebox.showerror("Valor no válido", f"«{values[key]}» no es un número.", parent=self.config_win)
            if not lo <= num <= hi:
                return messagebox.showerror("Valor no válido", f"«{values[key]}» debe estar entre {lo:g} y {hi:g}.",
                                            parent=self.config_win)
            values[key] = f"{num:g}"
        values["HOTKEY"] = values["HOTKEY"].lower() or "f9"
        cambia_cache = values["CACHE_HOURS"] != ajustes.read_env().get("CACHE_HOURS", ajustes.DEFAULTS["CACHE_HOURS"])
        ajustes.write_env(values)
        if self.config_win:
            self.config_win.destroy()
        self.aplicar_ajustes()
        if cambia_cache or not self.terms:
            threading.Thread(target=self._cargar_catalogos, daemon=True).start()
        messagebox.showinfo("Guardado", "Configuración guardada.")

    # ------------------------------------------------------------ salir
    def on_close(self):
        """Salir: recuerda la posición de la ventana y cierra la aplicación."""
        try:
            ajustes.write_env({"OVERLAY_GEOMETRY": self.geometry()})
        except OSError:
            pass
        try:
            import keyboard
            keyboard.unhook_all_hotkeys()
        except Exception:
            pass
        self.destroy()


def main() -> None:
    logging.basicConfig(filename=LOG_PATH, level=logging.INFO, encoding="utf-8",
                        format="%(asctime)s %(levelname)s %(message)s")
    if os.name == "nt":
        try:  # que Windows muestre el icono propio en la barra de tareas
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("OverlaySC.Panel")
        except Exception:
            pass
    log.info("OverlaySC v%s iniciado en %s", VERSION, DATA_DIR)
    Panel().mainloop()


if __name__ == "__main__":
    main()
