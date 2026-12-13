"""Flujo completo de main.py con la base de datos y el correo simulados."""
import logging
import zipfile

import pandas as pd
import pytest

import main as proceso


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    monkeypatch.setattr(proceso, "DOTENV_PATH", tmp_path / "sin.env")
    monkeypatch.setattr(proceso, "LOG_DIR", tmp_path / "log")
    monkeypatch.setattr(proceso, "OUTPUT_FILE", tmp_path / "data" / "sell_out.csv")
    monkeypatch.setattr(proceso, "ZIP_FILE", tmp_path / "data" / "sell_out.zip")
    variables = {
        "HANA_CONNECTION_STRING": "hana+hdbcli://usuario:clave-de-prueba@servidor:30015",
        "BI_EMAIL_SMTP": "smtp.ejemplo.com", "BI_EMAIL_PORT": "587",
        "BI_EMAIL_USER": "bi@example.com", "BI_EMAIL_PWD": "clave-de-prueba",
    }
    for nombre, valor in variables.items():
        monkeypatch.setenv(nombre, valor)
    envios = []
    monkeypatch.setattr(proceso, "send_email", lambda **k: envios.append(k) or {"recipients_count": 1})
    yield tmp_path, envios
    logger = logging.getLogger("hotsale_2026_retail")
    for manejador in logger.handlers[:]:
        logger.removeHandler(manejador)
        manejador.close()


def test_genera_zip_y_lo_envia(entorno, monkeypatch):
    carpeta, envios = entorno
    datos = pd.DataFrame({"SKU": ["A1", "B2"], "Tienda": ["Ñandú", "Centro"]})
    monkeypatch.setattr(proceso, "query_hana", lambda **_: datos)
    proceso.main()

    with zipfile.ZipFile(carpeta / "data" / "sell_out.zip") as zf, zf.open("sell_out.csv") as archivo:
        pd.testing.assert_frame_equal(pd.read_csv(archivo), datos, check_dtype=False)
    assert envios[0]["attachments"][0]["path"] == carpeta / "data" / "sell_out.zip"
    assert "clave-de-prueba" not in (carpeta / "log" / "hotsale_2026_retail.log").read_text(encoding="utf-8")


def test_sin_filas_no_envia(entorno, monkeypatch):
    monkeypatch.setattr(proceso, "query_hana", lambda **_: pd.DataFrame())
    with pytest.raises(SystemExit) as salida:
        proceso.main()
    assert salida.value.code == 1
    assert entorno[1] == []


def test_falta_variable_de_entorno(entorno, monkeypatch):
    monkeypatch.delenv("BI_EMAIL_PWD")
    with pytest.raises(RuntimeError, match="BI_EMAIL_PWD"):
        proceso.main()
    assert entorno[1] == []
