"""Genera OverlaySC.exe en la carpeta de arriba.

Uso (desde cualquier sitio):  python codigo\\compilar.py  [--dist CARPETA]
1. Crea OverlaySC.ico a partir de logo.png (conserva la transparencia).
2. Ejecuta PyInstaller con todo lo necesario.
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
LOGO = os.path.join(HERE, "logo.png")
ICO = os.path.join(HERE, "OverlaySC.ico")


def make_icon() -> None:
    from PIL import Image
    im = Image.open(LOGO).convert("RGBA")
    w, h = im.size
    if w != h:  # centrar en un lienzo cuadrado transparente
        s = max(w, h)
        canvas = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        canvas.paste(im, ((s - w) // 2, (s - h) // 2))
        im = canvas
    im.save(ICO, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print(f"Icono generado desde logo.png: {ICO}")


def main() -> None:
    out = OUT
    if "--dist" in sys.argv:  # carpeta de salida opcional (la usa GitHub Actions)
        out = os.path.abspath(sys.argv[sys.argv.index("--dist") + 1])
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "-r",
                           os.path.join(HERE, "requirements.txt"), "pyinstaller", "pillow"])
    make_icon()
    work = os.path.join(tempfile.gettempdir(), "overlaysc-build")
    subprocess.check_call([
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile", "--windowed",
        "--name", "OverlaySC", "--icon", ICO, "--add-data", f"{ICO}{os.pathsep}.",
        # el motor de OCR lleva modelos y configuración que PyInstaller no detecta solo
        "--collect-all", "rapidocr_onnxruntime", "--collect-all", "onnxruntime",
        "--distpath", out, "--workpath", work, "--specpath", work,
        os.path.join(HERE, "overlaysc.py"),
    ])
    print(f"Listo: {os.path.join(out, 'OverlaySC.exe')}")


if __name__ == "__main__":
    main()
