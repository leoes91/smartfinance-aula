
from decimal import Decimal

from core.models import Movimentacao


def garantir_decimal(valor):
    """
    Centraliza a conversão para Decimal.
    Regra: valor financeiro não deve ser tratado com float.
    """
    if valor is None:
        return Decimal("0.00")

    return Decimal(str(valor))


def calcular_saldo_simples(receita, despesa):
    """
    Função simples para calcular saldo.
    """
    receita = garantir_decimal(receita)
    despesa = garantir_decimal(despesa)
    return receita - despesa


def classificar_saldo(saldo):
    """
    Condicional simples: positivo, negativo ou zero.
    """
    saldo = garantir_decimal(saldo)

    if saldo > 0:
        return "positivo"

    if saldo < 0:
        return "negativo"

    return "zero"


def calcular_resumo_financeiro(movimentacoes):
    """
    Loop principal do motor financeiro.

    Percorre as movimentações e separa:
    - receitas
    - despesas
    - saldo
    """
    total_receitas = Decimal("0.00")
    total_despesas = Decimal("0.00")
    quantidade_receitas = 0
    quantidade_despesas = 0

    for movimentacao in movimentacoes:
        valor = abs(garantir_decimal(movimentacao.valor))

        if movimentacao.tipo == "receita":
            total_receitas += valor
            quantidade_receitas += 1

        elif movimentacao.tipo == "despesa":
            total_despesas += valor
            quantidade_despesas += 1

    saldo_atual = total_receitas - total_despesas

    classificacao = classificar_fluxo_caixa(
        total_receitas=total_receitas,
        total_despesas=total_despesas,
        saldo_atual=saldo_atual,
    )

    return {
        "total_receitas": total_receitas,
        "total_despesas": total_despesas,
        "saldo_atual": saldo_atual,
        "quantidade_receitas": quantidade_receitas,
        "quantidade_despesas": quantidade_despesas,
        "total_movimentacoes": quantidade_receitas + quantidade_despesas,
        "status_caixa": classificacao["status_caixa"],
        "mensagem_status_caixa": classificacao["mensagem_status_caixa"],
        "classe_bootstrap": classificacao["classe_bootstrap"],
    }


def classificar_fluxo_caixa(total_receitas, total_despesas, saldo_atual):
    """
    Condicionais do fluxo de caixa.

    A ideia da aula é: o código decide com base nos dados.
    """
    total_receitas = garantir_decimal(total_receitas)
    total_despesas = garantir_decimal(total_despesas)
    saldo_atual = garantir_decimal(saldo_atual)

    if saldo_atual < 0:
        return {
            "status_caixa": "Alerta vermelho",
            "mensagem_status_caixa": "As despesas ultrapassaram as receitas no período.",
            "classe_bootstrap": "danger",
        }

    if total_receitas <= 0 and total_despesas > 0:
        return {
            "status_caixa": "Alerta vermelho",
            "mensagem_status_caixa": "Existem despesas cadastradas, mas nenhuma receita no período.",
            "classe_bootstrap": "danger",
        }

    if total_receitas > 0:
        percentual_consumido = (total_despesas / total_receitas) * Decimal("100")

        if percentual_consumido >= Decimal("90"):
            return {
                "status_caixa": "Atenção alta",
                "mensagem_status_caixa": "As despesas consumiram 90% ou mais das receitas.",
                "classe_bootstrap": "danger",
            }

        if percentual_consumido >= Decimal("70"):
            return {
                "status_caixa": "Atenção",
                "mensagem_status_caixa": "As despesas consumiram 70% ou mais das receitas.",
                "classe_bootstrap": "warning",
            }

    return {
        "status_caixa": "Saudável",
        "mensagem_status_caixa": "O fluxo de caixa está dentro de uma faixa segura.",
        "classe_bootstrap": "success",
    }


def calcular_saldo_usuario(usuario, movimentacao_id_ignorar=None):
    """
    Calcula o saldo do usuário.

    Na edição, ignora a movimentação atual antes de validar o novo valor.
    """
    movimentacoes = Movimentacao.objects.filter(usuario=usuario)

    if movimentacao_id_ignorar:
        movimentacoes = movimentacoes.exclude(id=movimentacao_id_ignorar)

    resumo = calcular_resumo_financeiro(movimentacoes)
    return resumo["saldo_atual"]


def validar_despesa_com_saldo(usuario, valor_despesa, movimentacao_id_ignorar=None):
    """
    Bloqueia a despesa se ela deixar o saldo negativo.
    """
    valor_despesa = abs(garantir_decimal(valor_despesa))

    saldo_atual = calcular_saldo_usuario(
        usuario=usuario,
        movimentacao_id_ignorar=movimentacao_id_ignorar,
    )

    saldo_projetado = saldo_atual - valor_despesa

    if saldo_projetado < 0:
        return {
            "permitida": False,
            "saldo_atual": saldo_atual,
            "valor_despesa": valor_despesa,
            "saldo_projetado": saldo_projetado,
            "mensagem": (
                "Despesa bloqueada: essa movimentação deixaria seu saldo negativo. "
                f"Saldo atual: R$ {saldo_atual:.2f}. "
                f"Despesa informada: R$ {valor_despesa:.2f}. "
                f"Saldo projetado: R$ {saldo_projetado:.2f}."
            ),
        }

    return {
        "permitida": True,
        "saldo_atual": saldo_atual,
        "valor_despesa": valor_despesa,
        "saldo_projetado": saldo_projetado,
        "mensagem": "Despesa permitida.",
    }

