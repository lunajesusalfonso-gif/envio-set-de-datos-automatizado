from datetime import datetime, timedelta

import pytest

from utils.log_factory import purge_log_file
from utils.yaml_loader import read_yaml_value


def test_purga_solo_lineas_vencidas(tmp_path):
    ahora = datetime.now()
    vieja, nueva = (f"INFO | {ahora - timedelta(days=d):%Y-%m-%d %H:%M:%S} | demo | x\n" for d in (40, 1))
    log = tmp_path / "demo.log"
    log.write_text(vieja + nueva + "Traceback sin fecha\n", encoding="utf-8")
    assert purge_log_file(log, 30) == 1
    assert log.read_text(encoding="utf-8") == nueva + "Traceback sin fecha\n"


def test_purga_sin_archivo(tmp_path):
    assert purge_log_file(tmp_path / "no_existe.log", 30) == 0


@pytest.mark.parametrize("dias", [-1, 1.5, True])
def test_purga_rechaza_dias_invalidos(tmp_path, dias):
    with pytest.raises(ValueError):
        purge_log_file(tmp_path / "demo.log", dias)


def test_yaml_por_ruta_de_claves(tmp_path):
    archivo = tmp_path / "config.yaml"
    archivo.write_text("correo:\n  puerto: 587\n", encoding="utf-8")
    assert read_yaml_value(archivo, "correo.puerto") == 587
    assert read_yaml_value(archivo, "correo.host", default="n/d", must_exist=False) == "n/d"
    with pytest.raises(KeyError, match="correo.host"):
        read_yaml_value(archivo, "correo.host")
