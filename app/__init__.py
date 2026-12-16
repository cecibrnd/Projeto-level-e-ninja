from flask import Flask, render_template
from flask_login import LoginManager
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import CSRFProtect

from config import Config


# Criação da aplicação.
# Na Vercel, os arquivos estáticos precisam ficar em public/.
app = Flask(__name__, static_folder="../public/static", static_url_path="/static")
app.config.from_object(Config)

# Extensões utilizadas pelo projeto.
db = SQLAlchemy(app)
migrate = Migrate(app, db)
csrf = CSRFProtect(app)

# Controle de sessão de login (Flask-Login).
login_manager = LoginManager(app)
login_manager.login_view = "login"  # para onde ir quando não está logado
login_manager.login_message = "Faça login para acessar o sistema."
login_manager.login_message_category = "warning"


@app.errorhandler(403)
def acesso_negado(erro):
    """Página mostrada quando a regra de autorização diz "não"."""
    return render_template("erros/403.html"), 403


# Importamos os modelos e as rotas depois da criação do db
# para evitar problemas de importação circular.
from app import models, routes  # noqa: E402, F401
