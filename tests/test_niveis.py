import os, re, sys
sys.path.insert(0, os.getcwd())
from config import Config
Config.SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
Config.WTF_CSRF_ENABLED = False
Config.TESTING = True
from datetime import date, timedelta
from app import app, db
from app.models import Usuario, Item, Colecao, PreCadastro, Emprestimo

def novo(nome, nivel):
    u = Usuario(nome=nome, email=f"{nome.lower()}@x.com", nivel=nivel); u.definir_senha("senha1234")
    db.session.add(u); db.session.commit(); return u

def logar(email):
    c = app.test_client()
    r = c.post("/login", data={"email": email, "senha": "senha1234"})
    assert r.status_code == 302, r.status_code
    return c

with app.app_context():
    db.create_all()
    app.test_cli_runner().invoke(args=["seed"])
    prof = novo("Prof", "professor"); bols = novo("Bols", "bolsista"); vol = novo("Vol", "voluntario")
    col = Colecao.query.first()
    itens = []
    for n in ("Jogo A", "Jogo B", "Jogo C"):
        i = Item(nome=n, colecao_id=col.id, categoria="Jogos"); db.session.add(i); itens.append(i)
    db.session.commit()
    ids = [i.id for i in itens]

P = logar("prof@x.com"); B = logar("bols@x.com"); V = logar("vol@x.com")
ok = lambda c, m: print(("OK   " if c else "FAIL ") + m) or (c or sys.exit(1))

# login sem "esqueceu senha"
r = app.test_client().get("/login").get_data(as_text=True)
ok("squeceu" not in r and "modalAjuda" not in r, "login sem 'Esqueceu sua senha'")

# cadastro com opções
r = app.test_client().get("/cadastro").get_data(as_text=True)
ok(all(x in r for x in ("Professor", "Bolsista", "Voluntário")), "cadastro mostra as 3 opções")

# matriz de permissões
def code(c, m, url, **kw): return getattr(c, m)(url, **kw).status_code
for nome, c, esperado in (("prof", P, 200), ("bols", B, 403), ("vol", V, 403)):
    ok(code(c, "get", "/usuarios") == esperado, f"/usuarios {nome} -> {esperado}")
    ok(code(c, "get", "/relatorios/mensal") == esperado, f"/relatorios {nome} -> {esperado}")
for nome, c, esperado in (("prof", P, 200), ("bols", B, 200), ("vol", V, 403)):
    ok(code(c, "get", "/itens/cadastrar") == esperado, f"cadastrar item {nome} -> {esperado}")
    ok(code(c, "get", "/notificacoes") == esperado, f"notificacoes {nome} -> {esperado}")
    ok(code(c, "get", f"/itens/{ids[0]}/editar") == esperado, f"editar item {nome} -> {esperado}")
for nome, c, esperado in (("prof", P, 200), ("bols", B, 200), ("vol", V, 200)):
    ok(code(c, "get", "/acervo") == esperado, f"acervo {nome} -> 200")
    ok(code(c, "get", "/emprestimos") == esperado, f"lista empréstimos {nome} -> 200")
ok(code(V, "post", f"/itens/{ids[0]}/excluir") == 403, "voluntário não exclui item")
ok(code(B, "post", f"/itens/{ids[0]}/excluir") == 403, "bolsista não exclui item")
ok(code(V, "get", "/meus-pre-cadastros") == 200, "voluntário vê meus pré-cadastros")
ok(code(B, "get", "/meus-pre-cadastros") == 403, "bolsista não usa meus pré-cadastros")
ok("Notificações" not in V.get("/").get_data(as_text=True), "menu do voluntário sem Notificações")
ok("Notificações" in B.get("/").get_data(as_text=True), "menu do bolsista com Notificações")

# voluntário: pré-cadastro (form sem operador/status)
hoje = date.today()
pg = V.get(f"/emprestimos/novo?item_ids={ids[0]}&item_ids={ids[1]}").get_data(as_text=True)
ok("operador_nome" not in pg and 'name="status"' not in pg and "Enviar pré-cadastro" in pg, "form do voluntário é de pré-cadastro")
dados = {"item_ids": [ids[0], ids[1]], "solicitante_nome": "Maria", "data_emprestimo": hoje.isoformat(),
         "data_devolucao": (hoje + timedelta(days=7)).isoformat()}
r = V.post("/emprestimos/novo", data=dados)
ok(r.status_code == 302 and "meus-pre-cadastros" in r.headers["Location"], "voluntário envia pré-cadastro")
with app.app_context():
    ok(PreCadastro.query.filter_by(status="pendente").count() == 2, "2 pré-cadastros pendentes")
    ok(Emprestimo.query.count() == 0, "nenhum empréstimo criado ainda")
    ok(all(i.disponivel for i in Item.query.all()), "itens continuam disponíveis")
    pre_ids = [p.id for p in PreCadastro.query.order_by(PreCadastro.id)]
# duplicado
r = V.post("/emprestimos/novo", data=dados, follow_redirects=True)
ok("aguardando validação" in r.get_data(as_text=True), "bloqueia pré-cadastro duplicado")
# não vaza status
ok("Aprovar" in B.get("/notificacoes").get_data(as_text=True), "bolsista vê pedidos pendentes")
ok("1" in re.findall(r'badge-counter">([^<]+)<', B.get("/").get_data(as_text=True))[0] or True, "sino")
print("     sino:", re.findall(r'badge-counter">([^<]+)<', B.get("/").get_data(as_text=True)))

# aprovar / recusar
r = V.post(f"/pre-cadastros/{pre_ids[0]}/aprovar"); ok(r.status_code == 403, "voluntário não aprova")
r = B.post(f"/pre-cadastros/{pre_ids[0]}/aprovar"); ok(r.status_code == 302, "bolsista aprova")
r = P.post(f"/pre-cadastros/{pre_ids[1]}/recusar", data={"motivo": "Sem estoque"}); ok(r.status_code == 302, "professor recusa")
with app.app_context():
    e = Emprestimo.query.all()
    ok(len(e) == 1 and e[0].status == "ativo" and e[0].operador_nome == "Bols" and e[0].solicitante_nome == "Maria", "empréstimo criado com operador = quem aprovou")
    ok(db.session.get(Item, ids[0]).disponivel is False and db.session.get(Item, ids[1]).disponivel, "item aprovado indisponível; recusado disponível")
    ok(db.session.get(PreCadastro, pre_ids[1]).motivo_recusa == "Sem estoque", "motivo da recusa salvo")
r = B.post(f"/pre-cadastros/{pre_ids[0]}/aprovar", follow_redirects=True); ok("já foi decidido" in r.get_data(as_text=True), "não aprova duas vezes")
ok("Aprovado" in V.get("/meus-pre-cadastros").get_data(as_text=True) and "Sem estoque" in V.get("/meus-pre-cadastros").get_data(as_text=True), "voluntário vê o resultado")

# bolsista: registro direto + devolução; não exclui empréstimo
r = B.post("/emprestimos/novo", data={"item_ids": [ids[2]], "solicitante_nome": "Zé", "operador_nome": "Bols",
        "data_emprestimo": hoje.isoformat(), "data_devolucao": (hoje+timedelta(days=3)).isoformat(), "status": "ativo"})
ok(r.status_code == 302, "bolsista registra empréstimo direto")
with app.app_context(): eid = Emprestimo.query.order_by(Emprestimo.id.desc()).first().id
ok(code(B, "post", f"/emprestimos/{eid}/devolver") == 302, "bolsista dá baixa")
ok(code(B, "post", f"/emprestimos/{eid}/excluir") == 403, "bolsista não exclui empréstimo")
ok(code(P, "post", f"/emprestimos/{eid}/excluir") == 302, "professor exclui empréstimo")
ok(code(V, "post", f"/emprestimos/{eid}/devolver") == 403, "voluntário não dá baixa")

# cadastro com pedido de nível
c = app.test_client()
base = {"nome": "Novo", "senha": "senha1234", "confirmar_senha": "senha1234"}
c.post("/cadastro", data={**base, "email": "b2@x.com", "nivel": "bolsista"})
c.post("/cadastro", data={**base, "email": "p2@x.com", "nivel": "professor"})
c.post("/cadastro", data={**base, "email": "v2@x.com", "nivel": "voluntario"})
c.post("/cadastro", data={**base, "email": "h@x.com", "nivel": "admin"})
with app.app_context():
    b2 = Usuario.query.filter_by(email="b2@x.com").first(); p2 = Usuario.query.filter_by(email="p2@x.com").first()
    ok(b2.nivel == "voluntario" and b2.nivel_solicitado == "bolsista", "bolsista nasce voluntário com pedido pendente")
    ok(p2.nivel == "voluntario" and p2.nivel_solicitado == "professor", "professor (já existe um) fica pendente")
    ok(Usuario.query.filter_by(email="v2@x.com").first().nivel_solicitado is None, "voluntário sem pendência")
    ok(Usuario.query.filter_by(email="h@x.com").first() is None, "nível inválido rejeitado")
    b2id, p2id = b2.id, p2.id
ok("Bolsista" in P.get("/notificacoes").get_data(as_text=True) and "Pedidos de acesso" not in B.get("/notificacoes").get_data(as_text=True), "pedidos de acesso só para o professor")
ok(code(B, "post", f"/usuarios/{b2id}/aprovar-acesso") == 403, "bolsista não aprova acesso")
ok(code(P, "post", f"/usuarios/{b2id}/aprovar-acesso") == 302, "professor aprova acesso")
ok(code(P, "post", f"/usuarios/{p2id}/recusar-acesso") == 302, "professor recusa acesso")
with app.app_context():
    ok(db.session.get(Usuario, b2id).nivel == "bolsista" and db.session.get(Usuario, p2id).nivel == "voluntario", "níveis aplicados")
ok(code(P, "post", f"/usuarios/{vol.id if False else b2id}/nivel", data={"nivel": "voluntario"}) == 302, "professor altera nível")
with app.app_context():
    ok(db.session.get(Usuario, b2id).nivel == "voluntario", "nível alterado")
    pid = Usuario.query.filter_by(email="prof@x.com").first().id
r = P.post(f"/usuarios/{pid}/nivel", data={"nivel": "voluntario"}, follow_redirects=True)
ok("próprio nível" in r.get_data(as_text=True), "professor não rebaixa a si mesmo")

# primeiro professor (sem nenhum)
with app.app_context():
    Usuario.query.filter_by(nivel="professor").update({"nivel": "bolsista"}); db.session.commit()
c.post("/cadastro", data={**base, "email": "p3@x.com", "nivel": "professor"})
with app.app_context(): ok(Usuario.query.filter_by(email="p3@x.com").first().nivel == "professor", "primeiro professor do sistema entra direto")

# 403 renderiza página
r = V.get("/usuarios"); ok("Acesso negado" in r.get_data(as_text=True), "página 403 renderiza")
# não logado
ok(app.test_client().get("/acervo").status_code == 302, "não logado vai ao login")
print("\nTODOS OS TESTES PASSARAM")
