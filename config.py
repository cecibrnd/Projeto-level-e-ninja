import os
from urllib.parse import quote_plus

from dotenv import load_dotenv
from sqlalchemy.pool import NullPool

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))


class Config:
    """Configurações principais da aplicação."""

    SECRET_KEY = os.getenv("SECRET_KEY")

    CURRENT_DATABASE = os.getenv("CURRENT_DATABASE", "sqlite")
    DB_USERNAME = os.getenv("DB_USERNAME", "")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")
    DB_HOST = os.getenv("DB_HOST", "localhost")
    DB_PORT = os.getenv("DB_PORT", "6543")
    DB_NAME = os.getenv("DB_NAME", "postgres")

    SQLITE_DATABASE_PATH = os.path.join(BASE_DIR, "level.db")

    if CURRENT_DATABASE == "sqlite":
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{SQLITE_DATABASE_PATH}"
    elif CURRENT_DATABASE == "mysql":
        SQLALCHEMY_DATABASE_URI = f"mysql+mysqlconnector://{DB_USERNAME}:{quote_plus(DB_PASSWORD)}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
    elif CURRENT_DATABASE == "postgresql":
        SQLALCHEMY_DATABASE_URI = f"postgresql://{DB_USERNAME}:{quote_plus(DB_PASSWORD)}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

    # Imagens: com as duas variáveis preenchidas vão para o Supabase Storage;
    # sem elas, ficam na pasta local (não funciona na Vercel).
    SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
    SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY", "")
    SUPABASE_BUCKET = os.getenv("SUPABASE_BUCKET", "uploads")
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "public", "static", "uploads")
    MAX_CONTENT_LENGTH = 4 * 1024 * 1024  # a Vercel limita o envio a 4,5 MB
