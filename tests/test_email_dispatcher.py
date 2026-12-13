"""Envío de correo con un servidor SMTP simulado: ninguna prueba manda correos reales."""
import pytest

from utils.email_dispatcher import email_dispatcher, send_email

SMTP = {"host": "smtp.ejemplo.com", "port": "587", "username": "bi@example.com", "password": "x"}


class ServidorFalso:
    instancias = []

    def __init__(self, host, port):
        self.host, self.port, self.pasos = host, port, []
        ServidorFalso.instancias.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def starttls(self):
        self.pasos.append("tls")

    def login(self, *_):
        self.pasos.append("login")

    def send_message(self, mensaje, to_addrs):
        self.pasos.append("envio")
        self.mensaje, self.destinatarios = mensaje, to_addrs


@pytest.fixture
def proyecto(tmp_path, monkeypatch):
    base = tmp_path / "config" / "email_dispatcher"
    for carpeta in ("distribution_lists", "templates/assets", "body_template"):
        (base / carpeta).mkdir(parents=True)
    (base / "templates" / "default.html").write_text("<body>{{ body }}</body>", encoding="utf-8")
    (base / "templates" / "assets" / "signature_logo.png").write_bytes(b"png")
    (base / "body_template" / "cuerpo.html").write_text("<p>Hola</p>", encoding="utf-8")
    (base / "distribution_lists" / "lista.txt").write_text(
        "# comentario\nuno@example.com,to\n\ndos@example.com,CC\ntres@example.com,cco\n", encoding="utf-8"
    )
    ServidorFalso.instancias = []
    monkeypatch.setattr(email_dispatcher.smtplib, "SMTP", ServidorFalso)
    monkeypatch.setattr(email_dispatcher.smtplib, "SMTP_SSL", ServidorFalso)
    return tmp_path


def enviar(proyecto, **cambios):
    argumentos = {
        "smtp_config": SMTP, "project_root": proyecto, "distribution_list": "lista.txt",
        "subject": "Prueba", "body_template_name": "cuerpo.html",
    }
    return send_email(**{**argumentos, **cambios})


def test_envia_a_todos_sin_exponer_la_copia_oculta(proyecto):
    assert enviar(proyecto) == {"status": "success", "recipients_count": 3}
    servidor = ServidorFalso.instancias[0]
    assert servidor.destinatarios == ["uno@example.com", "dos@example.com", "tres@example.com"]
    assert servidor.mensaje["To"] == "uno@example.com"
    assert servidor.mensaje["Cc"] == "dos@example.com"
    assert "tres@example.com" not in servidor.mensaje.as_string()


def test_cifra_antes_de_iniciar_sesion(proyecto):
    enviar(proyecto)
    assert ServidorFalso.instancias[0].pasos == ["tls", "login", "envio"]


def test_puerto_465_usa_ssl_directo(proyecto):
    enviar(proyecto, smtp_config={**SMTP, "port": 465})
    assert ServidorFalso.instancias[0].pasos == ["login", "envio"]


def test_adjunta_el_zip_con_su_tipo(proyecto):
    archivo = proyecto / "datos.zip"
    archivo.write_bytes(b"contenido")
    enviar(proyecto, attachments=[{"path": archivo, "maintype": "application", "subtype": "zip"}])
    adjuntos = list(ServidorFalso.instancias[0].mensaje.iter_attachments())
    assert [(a.get_filename(), a.get_content_type()) for a in adjuntos] == [("datos.zip", "application/zip")]


def test_adjunto_inexistente_no_abre_conexion(proyecto):
    with pytest.raises(FileNotFoundError):
        enviar(proyecto, attachments=[proyecto / "no_existe.zip"])
    assert ServidorFalso.instancias == []


@pytest.mark.parametrize("linea", ["sin-arroba,to", "uno@example.com", "uno@example.com,otro"])
def test_lista_invalida_no_abre_conexion(proyecto, linea):
    (proyecto / "config/email_dispatcher/distribution_lists/lista.txt").write_text(linea, encoding="utf-8")
    with pytest.raises(ValueError, match="línea 1"):
        enviar(proyecto)
    assert ServidorFalso.instancias == []


@pytest.mark.parametrize("campo", ["host", "port", "username", "password"])
def test_exige_configuracion_smtp(proyecto, campo):
    with pytest.raises(ValueError):
        enviar(proyecto, smtp_config={**SMTP, campo: ""})
