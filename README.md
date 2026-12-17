# LEVEL & NINJA

Sistema web para gerenciamento do acervo LEVEL e NINJA: itens, coleções, empréstimos e devoluções, com níveis de acesso (professor, bolsista e voluntário).

Site online: https://projeto-level-e-ninja.vercel.app

## Tecnologias

- Python;
- Flask;
- Flask-Login;
- Flask-WTF e WTForms;
- Flask-SQLAlchemy e SQLAlchemy;
- Flask-Migrate (Alembic);
- PostgreSQL (Supabase) em produção e SQLite no desenvolvimento local;
- Supabase Storage (imagens dos itens);
- Vercel (publicação do site);
- Bootstrap/SB Admin 2, CSS e JavaScript.

## Usuário de teste

| Perfil | E-mail | Senha |
|---|---|---|
| Professor | `cecilia.456869@gmail.com` | `123456987` |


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

## Organização do código
 
* `models/`: representa as tabelas do banco.
* `forms/`: formulários HTML com Flask-WTF.
* `services/`: regras de negócio.
* `routes.py`: recebe as requisições e chama os serviços.
* `templates/`: páginas HTML.
* `public/static/css/`: estilos.
* `public/static/js/`: JavaScript.
* `migrations/`: histórico de alterações do banco.
 
## Observações
 
* Não versione credenciais reais nem o arquivo `.env`.
* A `SECRET_KEY` é obrigatória e deve ser própria em produção.
* O sistema não cria as tabelas sozinho ao iniciar: rode `flask db upgrade` antes do primeiro uso, tanto no computador quanto em um banco novo de produção.
* Sem as variáveis do Supabase, as imagens ficam em `public/static/uploads` (apenas para uso local; na Vercel o disco não é persistente).
* O servidor do `flask run` é só para desenvolvimento local; o site online roda na Vercel.
