from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from app import db
from app.constants import NIVEL_PADRAO, NOMES_NIVEL


class Usuario(UserMixin, db.Model):
    """Usuário que opera o sistema (e que faz login nele)."""

    __tablename__ = "usuarios"

    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    senha = db.Column(
        db.String(255),
        nullable=False,
        default="",
    )
    nivel = db.Column(
        db.String(30),
        nullable=False,
        default=NIVEL_PADRAO,
    )

    # Nível pedido no cadastro (bolsista/professor) que ainda precisa ser
    # aprovado por um professor. Enquanto isso, o acesso é de voluntário.
    nivel_solicitado = db.Column(db.String(30), nullable=True)

    @property
    def nome_nivel(self):
        return NOMES_NIVEL.get(self.nivel, self.nivel.capitalize())

    @property
    def eh_professor(self):
        return self.nivel == "professor"

    @property
    def eh_bolsista(self):
        return self.nivel == "bolsista"

    @property
    def eh_voluntario(self):
        return self.nivel not in ("professor", "bolsista")

    @property
    def eh_equipe(self):
        """Professor ou bolsista: quem pode validar pré-cadastros."""
        return self.nivel in ("professor", "bolsista")

    def definir_senha(self, senha_pura):
        """Guarda apenas o hash da senha, nunca o texto digitado."""
        self.senha = generate_password_hash(senha_pura)

    def conferir_senha(self, senha_pura):
        """Confere a senha digitada com o hash salvo.

        Usuários antigos, com a senha vazia ou fora do formato de hash,
        simplesmente não conseguem entrar até receberem uma senha nova.
        """
        if not self.senha:
            return False
        return check_password_hash(self.senha, senha_pura)
