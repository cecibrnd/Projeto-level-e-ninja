import re
import unicodedata

from app import db
from app.models import Emprestimo, Item, PreCadastro


# Campos que podem mudar depois que o item foi cadastrado.
CAMPOS_EDITAVEIS = ("descricao", "observacoes")

# Menor trecho digitado que já conta como "pedaço de palavra".
MINIMO_LETRAS_BUSCA = 2


def normalizar(texto):
    """Minúsculas e sem acentos, para a busca ignorar maiúsculas/acentos."""
    texto = unicodedata.normalize("NFD", texto or "")
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return texto.lower()


def palavras(texto):
    """Quebra um texto em palavras (já normalizadas)."""
    return re.findall(r"[a-z0-9]+", normalizar(texto))


def combina(termo_palavras, texto):
    """Diz se todas as palavras digitadas batem com o início de alguma
    palavra do texto.

    Assim "kit de robotica", "kit rob" e "robot" encontram
    "Kit de Robótica", mas letras soltas do meio ou do fim da palavra
    (como "obo" ou "tica") não encontram nada.
    """
    alvo = palavras(texto)

    for digitada in termo_palavras:
        if len(digitada) < MINIMO_LETRAS_BUSCA:
            # Uma letra sozinha só vale se for uma palavra inteira.
            if digitada not in alvo:
                return False
        elif not any(p.startswith(digitada) for p in alvo):
            return False

    return True


class ItemService:
    """Regras relacionadas aos itens do acervo."""

    @staticmethod
    def buscar(termo="", colecao_id=None):
        """Busca itens por texto e/ou coleção.

        O texto é procurado no nome, na categoria, no tipo e no SKU.
        """
        query = Item.query

        if colecao_id:
            query = query.filter_by(
                colecao_id=colecao_id,
            )

        itens = query.order_by(Item.nome).all()

        digitadas = palavras(termo)
        if not digitadas:
            return itens

        return [
            item for item in itens
            if combina(
                digitadas,
                f"{item.nome} {item.categoria or ''} "
                f"{item.tipo or ''} {item.codigo or ''}",
            )
        ]

    @staticmethod
    def cadastrar(dados):
        """Cadastra um novo item."""
        item = Item(**dados)

        db.session.add(item)
        db.session.commit()

        return item

    @staticmethod
    def atualizar(item, dados):
        """Atualiza um item já cadastrado.

        Só descrição e observações podem ser alteradas;
        qualquer outro campo recebido é ignorado.
        """
        for campo in CAMPOS_EDITAVEIS:
            if campo in dados:
                setattr(item, campo, dados[campo])

        db.session.commit()

        return item

    @staticmethod
    def excluir(item):
        """Exclui o item e o histórico de empréstimos dele.

        Lança ValueError se o item ainda estiver emprestado.
        Devolve (nome, registros de histórico apagados, imagem do item).
        """
        ativos = Emprestimo.query.filter_by(
            item_id=item.id,
            status="ativo",
        ).count()

        if ativos:
            raise ValueError(
                "Este item está emprestado no momento. "
                "Registre a devolução antes de excluí-lo."
            )

        nome = item.nome
        imagem = item.imagem

        total = Emprestimo.query.filter_by(item_id=item.id).delete()
        PreCadastro.query.filter_by(item_id=item.id).delete()
        db.session.delete(item)
        db.session.commit()

        return nome, total, imagem
