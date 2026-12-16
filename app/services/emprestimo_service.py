from datetime import date

from app import db
from app.models import Emprestimo, Item

STATUS_VALIDOS = ("ativo", "devolvido")


class EmprestimoService:
    """Regras relacionadas aos empréstimos."""

    @staticmethod
    def registrar(
        item_ids,
        solicitante_nome,
        operador_nome,
        data_retirada,
        data_prevista,
        status="ativo",
    ):
        """Registra o empréstimo de um ou vários itens de uma vez.

        Tudo ou nada: se qualquer validação falhar, nenhum empréstimo
        é gravado. Lança ValueError com uma mensagem amigável.

        - status "ativo": o item fica indisponível até ser devolvido.
        - status "devolvido": registro de um empréstimo que já terminou;
          o item continua disponível.
        """
        item_ids = set(item_ids)
        hoje = date.today()

        if not item_ids:
            raise ValueError("Selecione pelo menos um item.")

        if status not in STATUS_VALIDOS:
            raise ValueError("Status inválido.")

        if data_retirada > hoje:
            raise ValueError(
                "A data do empréstimo não pode estar no futuro."
            )

        if data_prevista < data_retirada:
            raise ValueError(
                "A data de devolução não pode ser anterior "
                "à data do empréstimo."
            )

        if status == "ativo" and data_prevista < hoje:
            raise ValueError(
                "A data de devolução de um empréstimo ativo "
                "não pode estar no passado."
            )

        if status == "devolvido" and data_prevista > hoje:
            raise ValueError(
                "Um empréstimo devolvido não pode ter "
                "data de devolução no futuro."
            )

        if not solicitante_nome.strip() or not operador_nome.strip():
            raise ValueError("Informe os nomes de quem pegou e de quem realizou o empréstimo.")

        # with_for_update trava as linhas até o commit, evitando que duas
        # pessoas emprestem o mesmo item ao mesmo tempo.
        itens = (
            Item.query
            .filter(Item.id.in_(item_ids))
            .with_for_update()
            .all()
        )

        if len(itens) != len(item_ids):
            raise ValueError("Algum item selecionado não existe mais.")

        if status == "ativo":
            indisponiveis = [i.nome for i in itens if not i.disponivel]
            if indisponiveis:
                raise ValueError(
                    "Itens indisponíveis para empréstimo: "
                    + ", ".join(indisponiveis)
                    + "."
                )

        # Os nomes são guardados como texto no próprio empréstimo;
        # nenhum perfil de solicitante ou operador é criado.
        solicitante_nome = solicitante_nome.strip()
        operador_nome = operador_nome.strip()

        for item in itens:
            db.session.add(
                Emprestimo(
                    item_id=item.id,
                    solicitante_nome=solicitante_nome,
                    operador_nome=operador_nome,
                    data_retirada=data_retirada,
                    data_prevista_devolucao=data_prevista,
                    data_devolucao=(
                        data_prevista if status == "devolvido" else None
                    ),
                    status=status,
                )
            )

            if status == "ativo":
                item.disponivel = False

        db.session.commit()

        return itens, solicitante_nome

    @staticmethod
    def devolver(emprestimo):
        """Registra a devolução de um empréstimo."""
        emprestimo.status = "devolvido"
        emprestimo.data_devolucao = date.today()
        emprestimo.item.disponivel = True

        db.session.commit()

    @staticmethod
    def excluir(emprestimo):
        """Apaga definitivamente o registro de um empréstimo.

        Se o empréstimo ainda estava ativo, o item volta a ficar
        disponível (senão ficaria preso como emprestado para sempre).
        """
        if emprestimo.status == "ativo":
            emprestimo.item.disponivel = True

        db.session.delete(emprestimo)
        db.session.commit()

    @staticmethod
    def arquivar(emprestimo):
        """Tira o empréstimo da lista principal sem apagar o registro.

        Só empréstimos já devolvidos podem ser arquivados; um empréstimo
        ativo ainda precisa aparecer na lista para ser devolvido.
        """
        if emprestimo.status != "devolvido":
            raise ValueError(
                "Só é possível arquivar empréstimos já devolvidos."
            )

        emprestimo.arquivado = True
        db.session.commit()

    @staticmethod
    def desarquivar(emprestimo):
        """Devolve um empréstimo arquivado para a lista principal."""
        emprestimo.arquivado = False
        db.session.commit()
