"""Envio e remoção de imagens no Supabase Storage."""
from urllib.request import Request, urlopen

from app import app


def ativo():
    return bool(app.config["SUPABASE_URL"] and app.config["SUPABASE_SERVICE_KEY"])


def _prefixo_publico():
    return (f"{app.config['SUPABASE_URL']}/storage/v1/object/public/"
            f"{app.config['SUPABASE_BUCKET']}/")


def _chamar(metodo, nome, dados=None, tipo=None):
    chave = app.config["SUPABASE_SERVICE_KEY"]
    cabecalhos = {"apikey": chave, "Authorization": f"Bearer {chave}"}
    if tipo:
        cabecalhos["Content-Type"] = tipo
    url = (f"{app.config['SUPABASE_URL']}/storage/v1/object/"
           f"{app.config['SUPABASE_BUCKET']}/{nome}")
    pedido = Request(url, data=dados, headers=cabecalhos, method=metodo)
    with urlopen(pedido, timeout=15):
        pass


def enviar(nome, arquivo):
    """Envia o arquivo e devolve o endereço público dele."""
    _chamar("POST", nome, arquivo.read(), arquivo.mimetype)
    return _prefixo_publico() + nome


def remover(url):
    if ativo() and url.startswith(_prefixo_publico()):
        try:
            _chamar("DELETE", url[len(_prefixo_publico()):])
        except OSError:
            app.logger.warning("Não foi possível apagar a imagem: %s", url)
