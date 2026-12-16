import logging

from flask import abort
from flask_login import current_user

logger = logging.getLogger(__name__)

PROFESSOR = "professor"
BOLSISTA = "bolsista"
VOLUNTARIO = "voluntario"

TODOS = (PROFESSOR, BOLSISTA, VOLUNTARIO)
EQUIPE = (PROFESSOR, BOLSISTA)
SO_PROFESSOR = (PROFESSOR,)

# Quem pode abrir cada página/ação (endpoint -> níveis aceitos).
#
#  Nível 1 (professor):  acesso total.
#  Nível 2 (bolsista):   operação (itens, empréstimos, devoluções, acervo).
#  Nível 3 (voluntário): consulta e pré-cadastro de empréstimos.
#
# Endpoint que NÃO está nesta lista é negado (403) para todo mundo:
# assim, uma rota nova nunca fica aberta por esquecimento.
PERMISSOES_ROTAS = {
    # Todos os níveis
    "dashboard": TODOS,
    "logout": TODOS,
    "acervo": TODOS,
    "detalhe_item": TODOS,
    "colecoes": TODOS,
    "detalhe_colecao": TODOS,
    "emprestimos": TODOS,
    "emprestimos_arquivados": TODOS,
    "novo_emprestimo": TODOS,  # voluntário: vira pré-cadastro

    # Só voluntário acompanha os próprios pedidos
    "meus_pre_cadastros": (VOLUNTARIO,),

    # Professor e bolsista
    "cadastrar_item": EQUIPE,
    "editar_item": EQUIPE,
    "devolver_emprestimo": EQUIPE,
    "arquivar_emprestimo": EQUIPE,
    "desarquivar_emprestimo": EQUIPE,
    "solicitantes": EQUIPE,
    "notificacoes": EQUIPE,
    "aprovar_pre_cadastro": EQUIPE,
    "recusar_pre_cadastro": EQUIPE,

    # Só o professor responsável
    "excluir_item": SO_PROFESSOR,
    "excluir_emprestimo": SO_PROFESSOR,
    "nova_colecao": SO_PROFESSOR,
    "relatorio_mensal": SO_PROFESSOR,
    "usuarios": SO_PROFESSOR,
    "alterar_nivel_usuario": SO_PROFESSOR,
    "aprovar_acesso": SO_PROFESSOR,
    "recusar_acesso": SO_PROFESSOR,
}


class AuthorizationService:
    """Decide se o usuário logado pode abrir uma página ou fazer uma ação."""

    @staticmethod
    def niveis_permitidos(endpoint):
        return PERMISSOES_ROTAS.get(endpoint, ())

    @staticmethod
    def pode(endpoint, usuario=None):
        usuario = usuario or current_user
        if not getattr(usuario, "is_authenticated", False):
            return False
        return usuario.nivel in AuthorizationService.niveis_permitidos(endpoint)

    @staticmethod
    def autorizar(endpoint):
        """Para a ação com 403 se o nível do usuário não for aceito.

        Lê current_user.nivel (guardado no banco), nunca um valor enviado
        por formulário.
        """
        if not AuthorizationService.pode(endpoint):
            logger.warning(
                "acesso negado: pagina=%s nivel=%s",
                endpoint,
                getattr(current_user, "nivel", None),
            )
            abort(403)
