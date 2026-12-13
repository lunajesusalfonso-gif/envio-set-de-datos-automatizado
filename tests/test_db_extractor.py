"""Extractor de base de datos: validaciones y errores, sin conectarse a ningún servidor."""
import pandas as pd
import pytest
from sqlalchemy.exc import DBAPIError, OperationalError

from utils.db_extractor import DatabaseAuthenticationError, db_extractor, query_hana, query_mssql

CONEXION = {"user": "usuario", "password": "x", "host": "servidor", "port": 30015}


@pytest.fixture
def consulta(tmp_path):
    ruta = tmp_path / "consulta.sql"
    ruta.write_text("SELECT 1 FROM DUMMY", encoding="utf-8")
    return ruta


@pytest.mark.parametrize("campo", ["user", "password", "host", "port"])
def test_hana_exige_cada_parametro(consulta, campo):
    with pytest.raises(ValueError, match=campo):
        query_hana(consulta, **{**CONEXION, campo: None})


@pytest.mark.parametrize("puerto", ["30015", 0, -1, True])
def test_hana_rechaza_puerto_invalido(consulta, puerto):
    with pytest.raises(ValueError, match="port"):
        query_hana(consulta, **{**CONEXION, "port": puerto})


@pytest.mark.parametrize("timeout", [0, -5, 1.5, True])
def test_rechaza_timeouts_invalidos(consulta, timeout):
    with pytest.raises(ValueError, match="execution_timeout"):
        query_hana(consulta, **CONEXION, execution_timeout=timeout)


def test_consulta_inexistente(tmp_path):
    with pytest.raises(FileNotFoundError):
        query_hana(tmp_path / "no_existe.sql", **CONEXION)


def test_hana_arma_url_y_convierte_timeouts_a_milisegundos(consulta, monkeypatch):
    recibido = {}

    def falso(query, url, connect_args, motor, *_):
        recibido.update(query=query, url=url, args=connect_args, motor=motor)
        return pd.DataFrame({"a": [1]})

    monkeypatch.setattr(db_extractor, "_execute_query", falso)
    df = query_hana(consulta, **CONEXION, connection_timeout=10, socket_timeout=600)

    assert len(df) == 1
    assert recibido["query"] == "SELECT 1 FROM DUMMY"
    assert recibido["url"].drivername == "hana+hdbcli"
    assert recibido["args"] == {"connectTimeout": 10_000, "communicationTimeout": 600_000}


def test_mssql_incluye_el_driver(consulta, monkeypatch):
    recibido = {}
    monkeypatch.setattr(db_extractor, "_execute_query", lambda q, url, *_: recibido.update(url=url))
    query_mssql(consulta, user="u", password="x", host="h", driver="ODBC Driver 18 for SQL Server")
    assert recibido["url"].query["driver"] == "ODBC Driver 18 for SQL Server"


@pytest.mark.parametrize(
    "mensaje,esperado",
    [
        ("authentication failed", DatabaseAuthenticationError),
        ("Login failed for user (18456)", DatabaseAuthenticationError),
        ("connection refused", OperationalError),
    ],
)
def test_distingue_credenciales_de_otros_errores(consulta, monkeypatch, mensaje, esperado):
    liberado = []

    class MotorFalso:
        def connect(self):
            raise OperationalError("SELECT 1", {}, Exception(mensaje))

        def dispose(self):
            liberado.append(True)

    monkeypatch.setattr(db_extractor, "create_engine", lambda *a, **k: MotorFalso())
    monkeypatch.setattr(db_extractor.event, "listen", lambda *a, **k: None)
    with pytest.raises(esperado) as error:
        query_hana(consulta, **CONEXION)

    assert isinstance(error.value, DBAPIError) == (esperado is OperationalError)
    assert liberado == [True]
