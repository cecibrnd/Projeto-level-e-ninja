# LEVEL & NINJA

Sistema web para gerenciamento do acervo LEVEL e NINJA: itens, coleções, empréstimos e devoluções, com níveis de acesso (professor, bolsista e voluntário).

Site online: https://projeto-level-e-ninja.vercel.app

Tecnologias

- `Python;`
- `Flask;`
- `Flask-Login;`
- `Flask-WTF e WTForms;`
- `Flask-SQLAlchemy e SQLAlchemy;`
- `Flask-Migrate (Alembic);`
- `PostgreSQL (Supabase) em produção e SQLite no desenvolvimento local;`
- `Supabase Storage (imagens dos itens);`
- `Vercel (publicação do site);`
- `Bootstrap/SB Admin 2, CSS e JavaScript.`

## Estrutura

```text
Projeto-level-e-ninja/
├── app/
│   ├── forms/
│   ├── models/
│   ├── services/
│   ├── templates/
│   ├── constants.py
│   ├── __init__.py
│   └── routes.py
├── migrations/
├── public/
│   └── static/
│       ├── css/
│       ├── js/
│       └── img/
├── tests/
├── config.py
├── requirements.txt
├── run.py
└── README.md
```

## Para executar

1. Abra o PowerShell na pasta do projeto.
2. Ative o ambiente virtual:

```powershell
python -m venv venv
.\venv\Scripts\activate.bat
```

3. Instale as dependências, se necessário:

```powershell
pip install -r requirements.txt
```

4. Crie o arquivo .env na raiz do projeto (ele não vai para o GitHub):
```
SECRET_KEY=troque-por-uma-chave-secreta
CURRENT_DATABASE=sqlite
```
Para usar o Supabase, use CURRENT_DATABASE=postgresql e preencha DB_USERNAME, DB_PASSWORD, DB_HOST, DB_PORT, DB_NAME, SUPABASE_URL, SUPABASE_SERVICE_KEY e SUPABASE_BUCKET.

5. Crie as tabelas e as coleções padrão (só na primeira vez):
```
flask db upgrade
flask seed
```

6. Inicie o sistema:

```powershell
flask run
```

Depois, abra `http://127.0.0.1:5000` no navegador.

## Banco de dados

O projeto usa MySQL. O `config.py` possui as configurações:

- `DB_USERNAME`: usuário do MySQL.
- `DB_PASSWORD`: senha do MySQL.
- `DB_NAME`: nome do banco.
- `SECRET_KEY`: chave usada pelo Flask.

Também é possível definir essas configurações por variáveis de ambiente.

## Organização do código

- `models/`: representa as tabelas do banco.
- `forms/`: formulários HTML com Flask-WTF.
- `services/`: regras de negócio.
- `routes.py`: recebe as requisições e chama os serviços.
- `templates/`: páginas HTML.
- `static/css/`: estilos.
- `static/js/`: JavaScript.

## Observação sobre o banco

O Flask chama `db.create_all()` ao iniciar. Portanto, o banco configurado precisa existir no MySQL e o usuário informado no `config.py` precisa ter permissão para acessá-lo.
