from datetime import date, datetime

from app import db
from app.models import Item, PreCadastro
from app.services.emprestimo_service import EmprestimoService


class PreCadastroService:
    """Regras do pré-cadastro de empréstimos feito por voluntários."""

    @staticmethod
    def criar(item_ids, solicitante_nome, data_retirada, data_prevista, usuario):
        """Cria um pedido pendente para cada item. Tudo ou nada."""
        item_ids = set(item_ids)
        hoje = date.today()

        if not item_ids:
            raise ValueError("Selecione pelo menos um item.")
        if not solicitante_nome.strip():
            raise ValueError("Informe o nome de quem vai pegar o item.")
        if data_retirada > hoje:
            raise ValueError("A data do empréstimo não pode estar no futuro.")
        if data_prevista < data_retirada:
            raise ValueError(
                "A data de devolução não pode ser anterior à data do empréstimo."
            )
        if data_prevista < hoje:
            raise ValueError("A data de devolução não pode estar no passado.")

        itens = Item.query.filter(Item.id.in_(item_ids)).all()
        if len(itens) != len(item_ids):
            raise ValueError("Algum item selecionado não existe mais.")

        indisponiveis = [i.nome for i in itens if not i.disponivel]
        if indisponiveis:
            raise ValueError(
                "Itens indisponíveis para empréstimo: "
                + ", ".join(indisponiveis) + "."
            )

        ja_pendentes = [
            i.nome for i in itens
            if PreCadastro.query.filter_by(
                item_id=i.id, status="pendente"
            ).first()
        ]
        if ja_pendentes:
            raise ValueError(
                "Já existe um pré-cadastro aguardando validação para: "
                + ", ".join(ja_pendentes) + "."
            )

        for item in itens:
            db.session.add(PreCadastro(
                item_id=item.id,
                solicitante_nome=solicitante_nome.strip(),
                data_retirada=data_retirada,
                data_prevista_devolucao=data_prevista,
                criado_por_id=usuario.id,
            ))
        db.session.commit()
        return len(itens)

    @staticmethod
    def aprovar(pre, usuario):
        """Aprova o pedido e registra o empréstimo de verdade.

        O pedido e o empréstimo são gravados juntos (mesmo commit): se o
        empréstimo não puder ser registrado, nada muda. Lança ValueError.
        """
        if pre.status != "pendente":
            raise ValueError("Este pré-cadastro já foi decidido.")

        pre.status = "aprovado"
        pre.decidido_por_id = usuario.id
        pre.decidido_em = datetime.now()

        try:
            EmprestimoService.registrar(
                [pre.item_id],
                pre.solicitante_nome,
                usuario.nome,
                pre.data_retirada,
                pre.data_prevista_devolucao,
                "ativo",
            )
        except Exception:
            db.session.rollback()
            raise

    @staticmethod
    def recusar(pre, usuario, motivo=None):
        if pre.status != "pendente":
            raise ValueError("Este pré-cadastro já foi decidido.")

        pre.status = "recusado"
        pre.decidido_por_id = usuario.id
        pre.decidido_em = datetime.now()
        pre.motivo_recusa = (motivo or "").strip()[:255] or None
        db.session.commit()
