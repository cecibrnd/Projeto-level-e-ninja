from datetime import datetime

from app import db


class PreCadastro(db.Model):
    """Pedido de empréstimo feito por um voluntário.

    Ele só vira um Emprestimo de verdade depois que um professor ou
    bolsista aprova. Enquanto está "pendente", o item continua disponível.
    """

    __tablename__ = "pre_cadastros"

    id = db.Column(db.Integer, primary_key=True)

    item_id = db.Column(
        db.Integer,
        db.ForeignKey("itens.id"),
        nullable=False,
    )

    solicitante_nome = db.Column(db.String(120), nullable=False)
    data_retirada = db.Column(db.Date, nullable=False)
    data_prevista_devolucao = db.Column(db.Date, nullable=False)

    # pendente | aprovado | recusado
    status = db.Column(db.String(20), default="pendente", nullable=False)

    criado_por_id = db.Column(
        db.Integer,
        db.ForeignKey("usuarios.id"),
        nullable=False,
    )
    criado_em = db.Column(db.DateTime, default=datetime.now, nullable=False)

    decidido_por_id = db.Column(db.Integer, db.ForeignKey("usuarios.id"))
    decidido_em = db.Column(db.DateTime)
    motivo_recusa = db.Column(db.String(255))

    item = db.relationship("Item")
    criado_por = db.relationship("Usuario", foreign_keys=[criado_por_id])
    decidido_por = db.relationship("Usuario", foreign_keys=[decidido_por_id])
