import os
from urllib.parse import quote_plus

from dotenv import load_dotenv

# Carrega as variáveis do arquivo .env
load_dotenv()


class Config:
    SECRET_KEY = os.getenv(
        "SECRET_KEY",
        "chave-secreta-level-ninja",
    )

    CURRENT_DATABASE = os.getenv("CURRENT_DATABASE", "mysql").lower()

    DB_USERNAME = os.getenv("DB_USERNAME", "root")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")
    DB_NAME = os.getenv("DB_NAME", "level_g")

    if CURRENT_DATABASE == "postgresql":
        DB_HOST = os.getenv("DB_HOST")
        DB_PORT = os.getenv("DB_PORT", "6543")

        SQLALCHEMY_DATABASE_URI = (
            f"postgresql+psycopg2://"
            f"{DB_USERNAME}:{quote_plus(DB_PASSWORD)}"
            f"@{DB_HOST}:{DB_PORT}/{DB_NAME}"
        )

    else:
        SQLALCHEMY_DATABASE_URI = (
            f"mysql+mysqlconnector://"
            f"{DB_USERNAME}:{quote_plus(DB_PASSWORD)}"
            f"@localhost:3306/{DB_NAME}"
        )

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    UPLOAD_FOLDER = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "app",
        "static",
        "uploads",
    )

    MAX_CONTENT_LENGTH = 5 * 1024 * 1024

