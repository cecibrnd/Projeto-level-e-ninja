import os
from datetime import date, timedelta
from urllib.parse import urlparse
from uuid import uuid4

import click
from flask import (
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_user, logout_user
from sqlalchemy.exc import IntegrityError

from app import app, db, login_manager
from app.constants import CATEGORIAS, ICONES_CATEGORIA, NIVEIS, NOMES_NIVEL
from app.forms.cadastro_form import CadastroForm
from app.forms.colecao_form import ColecaoForm
from app.forms.emprestimo_form import EmprestimoForm
from app.forms.item_form import ItemEdicaoForm, ItemForm
from app.forms.login_form import LoginForm
from app.models import (
    Colecao,
    Emprestimo,
    Item,
    PreCadastro,
    Usuario,
)
from app.services.authorization_service import AuthorizationService
from app.services.colecao_service import ColecaoService
from app.services.emprestimo_service import EmprestimoService
from app.services.item_service import ItemService
from app.services.pre_cadastro_service import PreCadastroService
from app.services.relatorio_service import RelatorioService
from app.services import storage_service


def salvar_imagem(arquivo):
    """Salva a imagem enviada em static/uploads e devolve o nome do arquivo."""
    if not arquivo or not arquivo.filename:
        return None

    extensao = os.path.splitext(arquivo.filename)[1].lower()
    nome_arquivo = f"{uuid4().hex}{extensao}"

    if storage_service.ativo():
        return storage_service.enviar(nome_arquivo, arquivo)

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    arquivo.save(os.path.join(app.config["UPLOAD_FOLDER"], nome_arquivo))

    return nome_arquivo


def remover_imagem(valor):
    """Apaga do disco uma imagem enviada antes (ignora links externos)."""
    if not valor:
        return
    if valor.startswith(("http://", "https://")):
        storage_service.remover(valor)
        return

    caminho = os.path.join(
        app.config["UPLOAD_FOLDER"],
        os.path.basename(valor),
    )
    if os.path.isfile(caminho):
        os.remove(caminho)


@app.template_filter("imagem_url")
def imagem_url(valor):
    """Converte o valor salvo no banco em uma URL utilizável."""
    if not valor:
        return None
    if valor.startswith(("http://", "https://")):
        return valor
    return url_for("static", filename=f"uploads/{valor}")


@app.context_processor
def utilidades():
    """Disponibiliza datas úteis para todos os templates."""
    dados = {
        "ano_atual": date.today().year,
        "today": date.today(),
        "pode": AuthorizationService.pode,
        "NIVEIS": NIVEIS,
        "NOMES_NIVEL": NOMES_NIVEL,
        "qtd_notificacoes": 0,
    }

    # Contador de notificações (sino do menu) para professor e bolsista.
    if current_user.is_authenticated and current_user.eh_equipe:
        total = PreCadastro.query.filter_by(status="pendente").count()
        if current_user.eh_professor:
            total += Usuario.query.filter(
                Usuario.nivel_solicitado.isnot(None)
            ).count()
        dados["qtd_notificacoes"] = total

    return dados


# Cores usadas para diferenciar as coleções (SB Admin 2).
# A cor depende do id, então não muda quando novas coleções são criadas.
CORES_COLECAO = ["primary", "success", "info", "warning", "danger", "secondary"]


@app.template_filter("cor_colecao")
def cor_colecao(colecao_id):
    """Devolve o nome da cor da coleção a partir do id dela."""
    return CORES_COLECAO[(colecao_id - 1) % len(CORES_COLECAO)]


@app.template_filter("icone_categoria")
def icone_categoria(nome):
    """Devolve a classe do ícone FontAwesome da categoria."""
    return ICONES_CATEGORIA.get(nome, "fa-tag")


# ---------------------------------------------------------------------------
# Autenticação (Flask-Login)
# ---------------------------------------------------------------------------

@login_manager.user_loader
def carregar_usuario(usuario_id):
    """Diz ao Flask-Login como recarregar o usuário a cada requisição."""
    return db.session.get(Usuario, int(usuario_id))


@app.before_request
def exigir_login():
    """Protege todas as páginas: só /login, /cadastro e os estáticos são livres."""
    if request.endpoint in (None, "login", "cadastro", "static"):
        return None
    if not current_user.is_authenticated:
        return login_manager.unauthorized()
    return None


@app.before_request
def exigir_permissao():
    """Confere o nível do usuário antes de abrir qualquer página.

    Roda depois de exigir_login. Rota que não está em PERMISSOES_ROTAS
    é negada (403), então nenhuma rota nova fica aberta sem querer.
    """
    if request.endpoint in (None, "login", "cadastro", "static"):
        return None
    AuthorizationService.autorizar(request.endpoint)
    return None


def destino_seguro(destino):
    """Aceita só caminhos internos no ?next= (evita redirecionar para fora)."""
    if not destino:
        return False
    partes = urlparse(destino)
    return not partes.netloc and not partes.scheme and destino.startswith("/") \
        and not destino.startswith("//")


@app.route("/login", methods=["GET", "POST"])
def login():
    """Exibe e processa a tela de login."""
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    form = LoginForm()

    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        usuario = Usuario.query.filter(
            db.func.lower(Usuario.email) == email
        ).first()

        if usuario and usuario.conferir_senha(form.senha.data):
            login_user(usuario)

            destino = request.args.get("next")
            if destino_seguro(destino):
                return redirect(destino)
            return redirect(url_for("dashboard"))

        # Mesma mensagem para e-mail ou senha errados (não revela qual foi).
        flash("E-mail ou senha incorretos.", "danger")

    return render_template("login.html", form=form)


@app.route("/cadastro", methods=["GET", "POST"])
def cadastro():
    """Permite criar uma conta nova.

    A conta sempre nasce com acesso de voluntário. Quem escolhe Bolsista
    ou Professor fica com o pedido pendente até um professor aprovar
    (o servidor não confia no valor enviado pelo formulário). A única
    exceção é o primeiro Professor, quando ainda não existe nenhum.
    """
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    form = CadastroForm()

    if form.validate_on_submit():
        escolhido = form.nivel.data
        nivel = "voluntario"
        pendente = None

        if escolhido != "voluntario":
            sem_professor = not Usuario.query.filter_by(
                nivel="professor"
            ).count()
            if escolhido == "professor" and sem_professor:
                nivel = "professor"  # primeiro professor do sistema
            else:
                pendente = escolhido

        usuario = Usuario(
            nome=form.nome.data.strip(),
            email=form.email.data.strip().lower(),
            nivel=nivel,
            nivel_solicitado=pendente,
        )
        usuario.definir_senha(form.senha.data)

        try:
            db.session.add(usuario)
            db.session.commit()
        except IntegrityError:
            # Dois cadastros ao mesmo tempo com o mesmo e-mail.
            db.session.rollback()
            form.email.errors.append("Já existe uma conta com esse e-mail.")
        except Exception as erro:
            db.session.rollback()
            flash(f"Não foi possível criar a conta: {erro}", "danger")
        else:
            if pendente:
                flash(
                    f"Conta criada! Você entra como Voluntário até um professor "
                    f"aprovar o acesso de {NOMES_NIVEL[pendente]}.",
                    "success",
                )
            else:
                flash("Conta criada com sucesso! Agora é só entrar.", "success")
            return redirect(url_for("login"))

    return render_template("cadastro.html", form=form)


@app.route("/logout", methods=["POST"])
def logout():
    """Encerra a sessão (POST, protegido por CSRF)."""
    logout_user()
    flash("Você saiu do sistema.", "success")
    return redirect(url_for("login"))


@app.cli.command("criar-usuario")
@click.option("--nome", prompt="Nome")
@click.option("--email", prompt="E-mail")
@click.option(
    "--nivel",
    default="professor",
    show_default=True,
    help="Nível de acesso (ex.: professor, bolsista, voluntario).",
)
@click.password_option("--senha", prompt="Senha")
def criar_usuario(nome, email, nivel, senha):
    """Cria (ou atualiza a senha de) um usuário: flask criar-usuario."""
    email = email.strip().lower()
    nivel = nivel.strip().lower()
    if nivel not in NOMES_NIVEL:
        raise click.BadParameter(
            f"nível inválido. Use: {', '.join(NOMES_NIVEL)}.", param_hint="--nivel"
        )
    usuario = Usuario.query.filter(db.func.lower(Usuario.email) == email).first()

    if usuario is None:
        usuario = Usuario(nome=nome.strip(), email=email, nivel=nivel)
        db.session.add(usuario)
        acao = "criado"
    else:
        acao = "atualizado"

    usuario.definir_senha(senha)
    db.session.commit()
    click.echo(f"Usuário {usuario.email} {acao} com sucesso.")


@app.route("/")
def dashboard():
    """Exibe os principais indicadores do sistema."""
    emprestimos_ativos = Emprestimo.query.filter_by(
        status="ativo"
    ).count()

    emprestimos_atrasados = Emprestimo.query.filter(
        Emprestimo.status == "ativo",
        Emprestimo.data_prevista_devolucao < date.today(),
    ).count()

    dados = {
        "itens": Item.query.count(),
        "disponiveis": Item.query.filter_by(
            disponivel=True
        ).count(),
        "emprestimos_ativos": emprestimos_ativos,
        "emprestimos_atrasados": emprestimos_atrasados,
    }

    recentes = (
        Emprestimo.query
        .filter_by(arquivado=False)
        .order_by(Emprestimo.id.desc())
        .limit(6)
        .all()
    )

    return render_template(
        "dashboard.html",
        dados=dados,
        recentes=recentes,
    )


@app.route("/acervo")
def acervo():
    """Exibe o acervo e permite pesquisar itens."""
    termo = request.args.get("q", "")
    colecao_id = request.args.get(
        "colecao",
        type=int,
    )

    itens = ItemService.buscar(
        termo,
        colecao_id,
    )

    colecoes = (
        Colecao.query
        .filter_by(ativa=True)
        .order_by(Colecao.nome)
        .all()
    )

    return render_template(
        "acervo/lista.html",
        itens=itens,
        colecoes=colecoes,
        termo=termo,
        colecao_id=colecao_id,
    )


def opcoes_do_formulario(form, item=None):
    """Preenche as opções de Coleção e Categoria do formulário de item.

    Na edição, a coleção atual do item sempre aparece (mesmo inativa) e
    uma categoria antiga, de texto livre, é mantida como opção extra para
    não ser perdida ao salvar.
    """
    filtro = Colecao.ativa.is_(True)
    if item is not None:
        filtro = db.or_(filtro, Colecao.id == item.colecao_id)

    colecoes = Colecao.query.filter(filtro).order_by(Colecao.nome).all()

    form.colecao_id.choices = [(c.id, c.nome) for c in colecoes]

    if item is not None and item.categoria and item.categoria not in CATEGORIAS:
        form.categoria.choices = form.categoria.choices + [
            (item.categoria, f"{item.categoria} (categoria antiga)")
        ]


def dados_do_formulario(form):
    """Converte os campos do formulário de item em um dicionário."""
    return {
        "nome": form.nome.data.strip(),
        "descricao": form.descricao.data,
        "categoria": form.categoria.data,
        "origem_doador": form.origem_doador.data,
        "tipo": form.tipo.data,
        "codigo": (form.codigo.data or "").strip() or None,
        "observacoes": form.observacoes.data,
        "colecao_id": form.colecao_id.data,
        "disponivel": form.disponivel.data,
    }


@app.route("/itens/cadastrar", methods=["GET", "POST"])
def cadastrar_item():
    """Exibe e processa o formulário de cadastro de item."""
    form = ItemForm()
    opcoes_do_formulario(form)

    # Vindo da página de uma coleção, já deixa essa coleção selecionada.
    if request.method == "GET":
        colecao_pre = request.args.get("colecao", type=int)
        if colecao_pre in [valor for valor, _ in form.colecao_id.choices]:
            form.colecao_id.data = colecao_pre

    if form.validate_on_submit():
        try:
            imagem_salva = salvar_imagem(form.imagem.data)
        except OSError:
            app.logger.exception("Falha ao enviar imagem")
            imagem_salva = None
            flash("Não foi possível enviar a imagem; o item será salvo sem ela.", "warning")

        dados = dados_do_formulario(form)
        dados["imagem"] = imagem_salva

        try:
            ItemService.cadastrar(dados)
            flash(
                "Item cadastrado com sucesso!",
                "success",
            )
            return redirect(url_for("acervo"))

        except Exception as erro:
            db.session.rollback()
            remover_imagem(imagem_salva)
            flash(
                f"Não foi possível cadastrar o item: {erro}",
                "danger",
            )

    return render_template(
        "item/cadastrar.html",
        form=form,
        item=None,
    )


@app.route("/itens/<int:item_id>/editar", methods=["GET", "POST"])
def editar_item(item_id):
    """Exibe e processa a edição de um item.

    Só descrição e observações podem ser alteradas. Os demais
    campos nem fazem parte do formulário e, mesmo que alguém os envie,
    são ignorados.
    """
    item = db.get_or_404(Item, item_id)

    # obj=item preenche o formulário com os dados atuais (só na abertura;
    # ao enviar, valem os valores digitados).
    form = ItemEdicaoForm(obj=item)

    if form.validate_on_submit():
        dados = {
            "descricao": form.descricao.data,
            "observacoes": form.observacoes.data,
        }

        try:
            ItemService.atualizar(item, dados)
        except Exception as erro:
            db.session.rollback()
            flash(
                f"Não foi possível atualizar o item: {erro}",
                "danger",
            )
        else:
            flash(
                "Item atualizado com sucesso!",
                "success",
            )
            return redirect(url_for("detalhe_item", item_id=item.id))

    return render_template(
        "item/cadastrar.html",
        form=form,
        item=item,
    )


@app.route("/itens/<int:item_id>")
def detalhe_item(item_id):
    """Exibe os detalhes e o histórico de um item."""
    item = db.get_or_404(Item, item_id)

    historico = (
        Emprestimo.query
        .filter_by(item_id=item.id)
        .order_by(Emprestimo.data_retirada.desc())
        .all()
    )

    return render_template(
        "item/detalhe.html",
        item=item,
        historico=historico,
    )


@app.route("/itens/<int:item_id>/excluir", methods=["POST"])
def excluir_item(item_id):
    """Exclui um item do acervo (e o histórico de empréstimos dele).

    Item com empréstimo ativo não pode ser excluído: primeiro é preciso
    registrar a devolução.
    """
    item = db.get_or_404(Item, item_id)

    try:
        nome, total_historico, imagem = ItemService.excluir(item)
    except ValueError as erro:
        flash(str(erro), "danger")
        return redirect(url_for("detalhe_item", item_id=item_id))
    except Exception as erro:
        db.session.rollback()
        flash(f"Não foi possível excluir o item: {erro}", "danger")
        return redirect(url_for("detalhe_item", item_id=item_id))

    remover_imagem(imagem)

    mensagem = f"Item \"{nome}\" excluído com sucesso."
    if total_historico:
        mensagem += f" {total_historico} registro(s) de histórico também foram removidos."
    flash(mensagem, "success")
    return redirect(url_for("acervo"))


@app.route("/emprestimos")
def emprestimos():
    """Lista os empréstimos; os arquivados aparecem embaixo, em outra lista."""
    registros = (
        Emprestimo.query
        .filter_by(arquivado=False)
        .order_by(Emprestimo.id.desc())
        .all()
    )

    arquivados = (
        Emprestimo.query
        .filter_by(arquivado=True)
        .order_by(Emprestimo.id.desc())
        .all()
    )

    return render_template(
        "emprestimo/lista.html",
        emprestimos=registros,
        arquivados=arquivados,
    )


@app.route("/emprestimos/arquivados")
def emprestimos_arquivados():
    """Os arquivados ficam na própria página de empréstimos (embaixo)."""
    return redirect(url_for("emprestimos", _anchor="arquivados"))


@app.route("/emprestimos/novo", methods=["GET", "POST"])
def novo_emprestimo():
    """Página para registrar o empréstimo dos itens marcados no acervo.

    O acervo envia os itens por GET (?item_ids=1&item_ids=2). Ao salvar,
    o próprio formulário reenvia os ids em campos ocultos.
    """
    try:
        item_ids = [int(i) for i in request.values.getlist("item_ids")]
    except ValueError:
        item_ids = []

    itens = []
    if item_ids:
        itens = (
            Item.query
            .filter(Item.id.in_(item_ids))
            .order_by(Item.nome)
            .all()
        )

    if not itens:
        flash(
            "Marque pelo menos um item no acervo para registrar "
            "o empréstimo.",
            "warning",
        )
        return redirect(url_for("acervo"))

    # Voluntário não registra o empréstimo: ele faz um pré-cadastro, que
    # um professor ou bolsista valida depois (sem operador nem status).
    pre_cadastro = current_user.eh_voluntario

    form = EmprestimoForm()
    if pre_cadastro:
        del form.operador_nome
        del form.status

    # Valores iniciais só na primeira abertura da página.
    if request.method == "GET":
        form.data_emprestimo.data = date.today()
        form.data_devolucao.data = date.today() + timedelta(days=7)
        if not pre_cadastro:
            form.status.data = "ativo"
            form.operador_nome.data = current_user.nome

    if form.validate_on_submit() and pre_cadastro:
        try:
            total = PreCadastroService.criar(
                [i.id for i in itens],
                form.solicitante_nome.data,
                form.data_emprestimo.data,
                form.data_devolucao.data,
                current_user,
            )
        except ValueError as erro:
            db.session.rollback()
            flash(str(erro), "danger")
        except Exception as erro:
            db.session.rollback()
            flash(f"Não foi possível enviar o pré-cadastro: {erro}", "danger")
        else:
            flash(
                f"{total} pré-cadastro(s) enviado(s)! Aguarde a validação "
                "de um professor ou bolsista.",
                "success",
            )
            return redirect(url_for("meus_pre_cadastros"))

    elif form.validate_on_submit():
        try:
            itens_emprestados, solicitante_nome = EmprestimoService.registrar(
                [i.id for i in itens],
                form.solicitante_nome.data,
                form.operador_nome.data,
                form.data_emprestimo.data,
                form.data_devolucao.data,
                form.status.data,
            )
        except ValueError as erro:
            db.session.rollback()
            flash(str(erro), "danger")
        except Exception as erro:
            db.session.rollback()
            flash(
                f"Não foi possível registrar o empréstimo: {erro}",
                "danger",
            )
        else:
            flash(
                f"{len(itens_emprestados)} item(ns) emprestado(s) "
                f"para {solicitante_nome}.",
                "success",
            )
            return redirect(url_for("emprestimos"))

    return render_template(
        "emprestimo/novo.html",
        form=form,
        itens=itens,
        pre_cadastro=pre_cadastro,
    )


@app.route(
    "/emprestimos/<int:emprestimo_id>/devolver",
    methods=["POST"],
)
def devolver_emprestimo(emprestimo_id):
    """Registra a devolução de um empréstimo."""
    emprestimo = db.get_or_404(
        Emprestimo,
        emprestimo_id,
    )

    EmprestimoService.devolver(emprestimo)

    flash(
        "Devolução registrada com sucesso!",
        "success",
    )

    return redirect(url_for("emprestimos"))


@app.route(
    "/emprestimos/<int:emprestimo_id>/excluir",
    methods=["POST"],
)
def excluir_emprestimo(emprestimo_id):
    """Exclui definitivamente o registro de um empréstimo."""
    emprestimo = db.get_or_404(
        Emprestimo,
        emprestimo_id,
    )
    estava_arquivado = emprestimo.arquivado

    EmprestimoService.excluir(emprestimo)

    flash(
        "Empréstimo excluído com sucesso!",
        "success",
    )

    return redirect(
        url_for(
            "emprestimos",
            _anchor="arquivados" if estava_arquivado else None,
        )
    )


@app.route(
    "/emprestimos/<int:emprestimo_id>/arquivar",
    methods=["POST"],
)
def arquivar_emprestimo(emprestimo_id):
    """Arquiva um empréstimo (sai da lista principal, continua no banco)."""
    emprestimo = db.get_or_404(
        Emprestimo,
        emprestimo_id,
    )

    try:
        EmprestimoService.arquivar(emprestimo)
    except ValueError as erro:
        flash(str(erro), "danger")
    else:
        flash(
            "Empréstimo arquivado. Ele continua salvo e pode ser "
            "restaurado na lista de arquivados.",
            "success",
        )

    return redirect(url_for("emprestimos", _anchor="arquivados"))


@app.route(
    "/emprestimos/<int:emprestimo_id>/desarquivar",
    methods=["POST"],
)
def desarquivar_emprestimo(emprestimo_id):
    """Restaura um empréstimo arquivado para a lista principal."""
    emprestimo = db.get_or_404(
        Emprestimo,
        emprestimo_id,
    )

    EmprestimoService.desarquivar(emprestimo)

    flash(
        "Empréstimo restaurado para a lista principal.",
        "success",
    )

    return redirect(url_for("emprestimos"))


@app.route("/relatorios/mensal")
def relatorio_mensal():
    """Relatório de movimentação (saídas e devoluções) de um mês."""
    ano, mes = RelatorioService.interpretar_mes(request.args.get("mes"))
    relatorio = RelatorioService.mensal(ano, mes)

    return render_template(
        "relatorio/mensal.html",
        r=relatorio,
    )


@app.route("/colecoes")
def colecoes():
    """Lista as coleções cadastradas."""
    lista = (
        Colecao.query
        .order_by(Colecao.nome)
        .all()
    )

    return render_template(
        "colecoes.html",
        colecoes=lista,
    )


@app.route("/colecoes/<int:colecao_id>")
def detalhe_colecao(colecao_id):
    """Mostra toda a coleção, dividida por categoria."""
    colecao = db.get_or_404(Colecao, colecao_id)
    grupos = ColecaoService.itens_por_categoria(colecao)

    return render_template(
        "colecao/detalhe.html",
        colecao=colecao,
        grupos=grupos,
        total=sum(len(itens) for _, itens in grupos),
    )


@app.route("/colecoes/nova", methods=["GET", "POST"])
def nova_colecao():
    """Exibe e processa o formulário de nova coleção."""
    form = ColecaoForm()

    if form.validate_on_submit():
        try:
            colecao = ColecaoService.cadastrar(
                form.nome.data,
                form.descricao.data,
            )
        except Exception as erro:
            db.session.rollback()
            flash(
                f"Não foi possível criar a coleção: {erro}",
                "danger",
            )
        else:
            flash(
                f"Coleção {colecao.nome} criada! "
                "Ela já aparece nos filtros do Acervo.",
                "success",
            )
            return redirect(url_for("colecoes"))

    return render_template(
        "colecao/nova.html",
        form=form,
    )


@app.route("/usuarios")
def usuarios():
    """Lista os usuários do sistema."""
    lista = (
        Usuario.query
        .order_by(Usuario.nome)
        .all()
    )

    return render_template(
        "usuarios.html",
        usuarios=lista,
    )


@app.route("/solicitantes")
def solicitantes():
    """Lista de quem já pegou itens, a partir dos registros de empréstimo."""
    registros = (
        Emprestimo.query
        .order_by(Emprestimo.data_retirada.desc(), Emprestimo.id.desc())
        .all()
    )

    # Mesmo nome (sem diferenciar maiúsculas/espaços) vira uma única pessoa.
    pessoas = {}
    for e in registros:
        nome = " ".join(e.solicitante_nome.split())
        pessoa = pessoas.setdefault(
            nome.casefold(),
            {
                "nome": nome,
                "total": 0,
                "em_aberto": 0,
                "ultimo": e.data_retirada,
                "itens": [],
            },
        )
        pessoa["total"] += 1
        if e.status == "ativo":
            pessoa["em_aberto"] += 1
        if e.data_retirada > pessoa["ultimo"]:
            pessoa["ultimo"] = e.data_retirada
        if e.item.nome not in pessoa["itens"]:
            pessoa["itens"].append(e.item.nome)

    lista = sorted(pessoas.values(), key=lambda p: p["nome"].casefold())

    return render_template(
        "solicitantes.html",
        solicitantes=lista,
    )


# ---------------------------------------------------------------------------
# Pré-cadastros de empréstimo e notificações
# ---------------------------------------------------------------------------

@app.route("/meus-pre-cadastros")
def meus_pre_cadastros():
    """O voluntário acompanha só os pedidos que ele mesmo fez."""
    registros = (
        PreCadastro.query
        .filter_by(criado_por_id=current_user.id)
        .order_by(PreCadastro.id.desc())
        .all()
    )
    return render_template("meus_pre_cadastros.html", registros=registros)


@app.route("/notificacoes")
def notificacoes():
    """Pedidos aguardando validação (e pedidos de acesso, para o professor)."""
    pendentes = (
        PreCadastro.query
        .filter_by(status="pendente")
        .order_by(PreCadastro.criado_em)
        .all()
    )
    recentes = (
        PreCadastro.query
        .filter(PreCadastro.status != "pendente")
        .order_by(PreCadastro.decidido_em.desc())
        .limit(10)
        .all()
    )

    acessos = []
    if current_user.eh_professor:
        acessos = (
            Usuario.query
            .filter(Usuario.nivel_solicitado.isnot(None))
            .order_by(Usuario.nome)
            .all()
        )

    return render_template(
        "notificacoes.html",
        pendentes=pendentes,
        recentes=recentes,
        acessos=acessos,
    )


@app.route("/pre-cadastros/<int:pre_id>/aprovar", methods=["POST"])
def aprovar_pre_cadastro(pre_id):
    """Aprova o pedido: o empréstimo passa a valer e o item fica indisponível."""
    pre = db.get_or_404(PreCadastro, pre_id)

    try:
        PreCadastroService.aprovar(pre, current_user)
    except ValueError as erro:
        flash(str(erro), "danger")
    except Exception as erro:
        db.session.rollback()
        flash(f"Não foi possível aprovar: {erro}", "danger")
    else:
        flash("Pré-cadastro aprovado e empréstimo registrado.", "success")

    return redirect(url_for("notificacoes"))


@app.route("/pre-cadastros/<int:pre_id>/recusar", methods=["POST"])
def recusar_pre_cadastro(pre_id):
    """Recusa o pedido; o item continua disponível."""
    pre = db.get_or_404(PreCadastro, pre_id)

    try:
        PreCadastroService.recusar(pre, current_user, request.form.get("motivo"))
    except ValueError as erro:
        flash(str(erro), "danger")
    else:
        flash("Pré-cadastro recusado.", "success")

    return redirect(url_for("notificacoes"))


# ---------------------------------------------------------------------------
# Gestão de níveis de acesso (só professor)
# ---------------------------------------------------------------------------

@app.route("/usuarios/<int:usuario_id>/aprovar-acesso", methods=["POST"])
def aprovar_acesso(usuario_id):
    """Concede o nível pedido no cadastro."""
    usuario = db.get_or_404(Usuario, usuario_id)

    if usuario.nivel_solicitado not in NOMES_NIVEL:
        flash("Este usuário não tem pedido de acesso pendente.", "warning")
    else:
        usuario.nivel = usuario.nivel_solicitado
        usuario.nivel_solicitado = None
        db.session.commit()
        flash(
            f"{usuario.nome} agora tem acesso de {usuario.nome_nivel}.",
            "success",
        )

    return redirect(url_for("notificacoes"))


@app.route("/usuarios/<int:usuario_id>/recusar-acesso", methods=["POST"])
def recusar_acesso(usuario_id):
    """Recusa o pedido; o usuário continua como voluntário."""
    usuario = db.get_or_404(Usuario, usuario_id)
    usuario.nivel_solicitado = None
    db.session.commit()
    flash(f"Pedido de acesso de {usuario.nome} recusado.", "success")
    return redirect(url_for("notificacoes"))


@app.route("/usuarios/<int:usuario_id>/nivel", methods=["POST"])
def alterar_nivel_usuario(usuario_id):
    """O professor muda o nível de outro usuário."""
    usuario = db.get_or_404(Usuario, usuario_id)
    novo = request.form.get("nivel", "")

    if usuario.id == current_user.id:
        flash("Você não pode alterar o seu próprio nível.", "danger")
    elif novo not in NOMES_NIVEL:
        flash("Nível inválido.", "danger")
    else:
        usuario.nivel = novo
        usuario.nivel_solicitado = None
        db.session.commit()
        flash(f"{usuario.nome} agora é {usuario.nome_nivel}.", "success")

    return redirect(url_for("usuarios"))


@app.cli.command("seed")
def seed():
    """Cria as coleções padrão (rode depois de "flask db upgrade")."""
    if Colecao.query.count() == 0:
        db.session.add_all([
            Colecao(nome="LEVEL", descricao="Coleção principal do acervo LEVEL."),
            Colecao(nome="NINJA", descricao="Coleção NINJA integrada ao sistema."),
        ])
        db.session.commit()
    click.echo("Coleções prontas.")
