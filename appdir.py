"""Rutas de la aplicación.

DATA_DIR: carpeta de los datos (.env, cachés de UEX, capturas, overlay.log).
  - En OverlaySC.exe: la carpeta donde está el .exe.
  - Ejecutando desde el código: la carpeta padre de "codigo" (o OVERLAYSC_DATA si se define).
RES_DIR: recursos empaquetados dentro del .exe (icono).
"""
import os
import sys

FROZEN = getattr(sys, "frozen", False)
_CODE_DIR = os.path.dirname(os.path.abspath(__file__))
if os.getenv("OVERLAYSC_DATA"):
    DATA_DIR = os.path.abspath(os.environ["OVERLAYSC_DATA"])
elif FROZEN:
    DATA_DIR = os.path.dirname(os.path.abspath(sys.executable))
else:
    DATA_DIR = os.path.dirname(_CODE_DIR)
RES_DIR = getattr(sys, "_MEIPASS", _CODE_DIR)
ENV_PATH = os.path.join(DATA_DIR, ".env")
LOG_PATH = os.path.join(DATA_DIR, "overlay.log")
CAPTURAS_DIR = os.path.join(DATA_DIR, "capturas")
