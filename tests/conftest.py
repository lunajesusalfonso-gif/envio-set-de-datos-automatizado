import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
for ruta in (RAIZ, RAIZ / "0-bi-utils"):
    sys.path.insert(0, str(ruta))
