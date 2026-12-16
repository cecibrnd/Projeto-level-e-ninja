import calendar
from collections import Counter
from datetime import date

from app import db
from app.models import Emprestimo

MESES = [
    "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
    "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro",
]


class RelatorioService:
    """Monta o relatório de movimentação mensal."""

    @staticmethod
    def interpretar_mes(valor):
        """Converte 'AAAA-MM' em (ano, mês). Valor inválido = mês atual."""
        hoje = date.today()
        try:
            ano_txt, mes_txt = (valor or "").split("-")
            ano, mes = int(ano_txt), int(mes_txt)
            if 1 <= mes <= 12 and 1900 <= ano <= 2100:
                return ano, mes
        except ValueError:
            pass
        return hoje.year, hoje.month

    @staticmethod
    def _deslocar(ano, mes, passo):
        indice = ano * 12 + (mes - 1) + passo
        return indice // 12, indice % 12 + 1

    @staticmethod
    def mensal(ano, mes):
        """Reúne os números e as movimentações do mês (arquivados incluídos)."""
        hoje = date.today()
        ultimo_dia = calendar.monthrange(ano, mes)[1]
        inicio = date(ano, mes, 1)
        fim = date(ano, mes, ultimo_dia)

        saidas = (
            Emprestimo.query
            .filter(Emprestimo.data_retirada.between(inicio, fim))
            .order_by(Emprestimo.data_retirada, Emprestimo.id)
            .all()
        )
        devolucoes = (
            Emprestimo.query
            .filter(
                Emprestimo.data_devolucao.isnot(None),
                Emprestimo.data_devolucao.between(inicio, fim),
            )
            .order_by(Emprestimo.data_devolucao, Emprestimo.id)
            .all()
        )

        # Empréstimos ainda abertos ao final do mês (saíram até o fim do mês
        # e não tinham sido devolvidos até lá).
        em_aberto = (
            Emprestimo.query
            .filter(
                Emprestimo.data_retirada <= fim,
                db.or_(
                    Emprestimo.data_devolucao.is_(None),
                    Emprestimo.data_devolucao > fim,
                ),
            )
            .all()
        )
        # Atrasado = o prazo já tinha vencido na data de referência
        # (fim do mês, ou hoje se o mês ainda não terminou).
        referencia = min(fim, hoje)
        atrasados = [
            e for e in em_aberto
            if e.data_prevista_devolucao < referencia
        ]

        # Linhas do relatório: uma por evento (saída ou devolução).
        movimentos = []
        for e in saidas:
            movimentos.append((e.data_retirada, 0, "Saída", e))
        for e in devolucoes:
            movimentos.append((e.data_devolucao, 1, "Devolução", e))
        movimentos.sort(key=lambda m: (m[0], m[1], m[3].id))

        # Quantidade por dia, para o gráfico de barras.
        por_dia = []
        saidas_dia = Counter(e.data_retirada.day for e in saidas)
        devol_dia = Counter(e.data_devolucao.day for e in devolucoes)
        maximo = max([*saidas_dia.values(), *devol_dia.values(), 1])
        for dia in range(1, ultimo_dia + 1):
            por_dia.append({
                "dia": dia,
                "saidas": saidas_dia.get(dia, 0),
                "devolucoes": devol_dia.get(dia, 0),
                "pct_saidas": saidas_dia.get(dia, 0) * 100 // maximo,
                "pct_devolucoes": devol_dia.get(dia, 0) * 100 // maximo,
            })

        mais_emprestados = Counter(e.item.nome for e in saidas).most_common(5)
        solicitantes = Counter(e.solicitante_nome for e in saidas).most_common(5)
        por_colecao = Counter(e.item.colecao.nome for e in saidas).most_common()

        ant_ano, ant_mes = RelatorioService._deslocar(ano, mes, -1)
        prox_ano, prox_mes = RelatorioService._deslocar(ano, mes, 1)

        return {
            "ano": ano,
            "mes": mes,
            "chave": f"{ano:04d}-{mes:02d}",
            "titulo": f"{MESES[mes - 1]} de {ano}",
            "anterior": f"{ant_ano:04d}-{ant_mes:02d}",
            "proximo": (
                f"{prox_ano:04d}-{prox_mes:02d}"
                if date(prox_ano, prox_mes, 1) <= hoje else None
            ),
            "total_saidas": len(saidas),
            "total_devolucoes": len(devolucoes),
            "itens_diferentes": len({e.item_id for e in saidas}),
            "em_aberto": len(em_aberto),
            "atrasados": len(atrasados),
            "movimentos": movimentos,
            "por_dia": por_dia,
            "mais_emprestados": mais_emprestados,
            "solicitantes": solicitantes,
            "por_colecao": por_colecao,
            "gerado_em": hoje,
        }
