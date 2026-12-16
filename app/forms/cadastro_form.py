from flask_wtf import FlaskForm
from wtforms import PasswordField, SelectField, StringField, SubmitField
from wtforms.validators import (
    DataRequired,
    EqualTo,
    Length,
    Regexp,
    ValidationError,
)

from app import db
from app.constants import NIVEIS, NIVEL_PADRAO
from app.models import Usuario


class CadastroForm(FlaskForm):
    """Formulário para quem ainda não tem conta."""

    nome = StringField(
        "Nome",
        validators=[
            DataRequired(message="Informe o seu nome."),
            Length(max=120),
        ],
    )

    email = StringField(
        "E-mail",
        validators=[
            DataRequired(message="Informe o e-mail."),
            Length(max=120),
            Regexp(
                r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
                message="Digite um e-mail válido.",
            ),
        ],
    )

    nivel = SelectField(
        "Tipo de acesso",
        choices=NIVEIS,
        default=NIVEL_PADRAO,
        validators=[DataRequired(message="Escolha o tipo de acesso.")],
    )

    senha = PasswordField(
        "Senha",
        validators=[
            DataRequired(message="Crie uma senha."),
            Length(min=8, max=128, message="A senha precisa ter pelo menos 8 caracteres."),
        ],
    )

    confirmar_senha = PasswordField(
        "Confirmar senha",
        validators=[
            DataRequired(message="Repita a senha."),
            EqualTo("senha", message="As senhas não são iguais."),
        ],
    )

    submit = SubmitField("Criar conta")

    def validate_email(self, campo):
        """Impede dois cadastros com o mesmo e-mail (sem diferenciar maiúsculas)."""
        email = (campo.data or "").strip().lower()
        existe = Usuario.query.filter(
            db.func.lower(Usuario.email) == email
        ).first()

        if existe:
            raise ValidationError("Já existe uma conta com esse e-mail.")
