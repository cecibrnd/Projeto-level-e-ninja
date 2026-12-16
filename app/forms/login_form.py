from flask_wtf import FlaskForm
from wtforms import PasswordField, StringField, SubmitField
from wtforms.validators import DataRequired, Length


class LoginForm(FlaskForm):
    """Formulário da tela de login."""

    email = StringField(
        "E-mail",
        validators=[
            DataRequired(message="Informe o e-mail."),
            Length(max=120),
        ],
    )

    senha = PasswordField(
        "Senha",
        validators=[DataRequired(message="Informe a senha.")],
    )

    submit = SubmitField("Entrar")
