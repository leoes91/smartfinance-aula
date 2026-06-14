
"""
Aula - Lógica de Programação Avançada no SmartFinance AI

Conceitos:
- Condicionais: if/else para decidir se uma despesa pode entrar.
- Loops: for para percorrer transações.
- Funções: blocos reutilizáveis para cálculo financeiro.

Como executar:
    python exercicios/aula_logica_avancada_smartfinance.py
"""

from decimal import Decimal


def calcular_resumo_financeiro(transacoes):
    receitas = Decimal("0.00")
    despesas = Decimal("0.00")

    for transacao in transacoes:
        valor = Decimal(str(transacao["valor"]))

        if valor >= 0:
            receitas += valor
        else:
            despesas += abs(valor)

    saldo = receitas - despesas

    return {
        "receitas": receitas,
        "despesas": despesas,
        "saldo": saldo,
    }


def pode_lancar_despesa(saldo_atual, valor_despesa):
    saldo_atual = Decimal(str(saldo_atual))
    valor_despesa = abs(Decimal(str(valor_despesa)))
    saldo_projetado = saldo_atual - valor_despesa

    if saldo_projetado < 0:
        return False, saldo_projetado

    return True, saldo_projetado


def exibir_relatorio(transacoes):
    print("----- Relatório SmartFinance -----")

    for transacao in transacoes:
        valor = Decimal(str(transacao["valor"]))

        if valor >= 0:
            tipo = "Receita"
        else:
            tipo = "Despesa"

        print(f"{tipo}: {transacao['descricao']} | R$ {valor}")

    resumo = calcular_resumo_financeiro(transacoes)

    print("----------------------------------")
    print(f"Total Receitas: R$ {resumo['receitas']}")
    print(f"Total Despesas: R$ {resumo['despesas']}")
    print(f"Saldo Final: R$ {resumo['saldo']}")

    if resumo["saldo"] > 0:
        print("Status: mês positivo.")
    elif resumo["saldo"] < 0:
        print("Status: alerta, mês negativo.")
    else:
        print("Status: mês zerado.")


def main():
    transacoes = [
        {"descricao": "Salário", "valor": "3500.00"},
        {"descricao": "Aluguel", "valor": "-1500.00"},
        {"descricao": "Supermercado", "valor": "-450.50"},
        {"descricao": "Freelance", "valor": "800.00"},
        {"descricao": "Energia", "valor": "-200.00"},
        {"descricao": "Diversão", "valor": "-150.00"},
    ]

    resumo = calcular_resumo_financeiro(transacoes)

    nova_despesa = Decimal("3000.00")
    permitido, saldo_projetado = pode_lancar_despesa(
        saldo_atual=resumo["saldo"],
        valor_despesa=nova_despesa,
    )

    if permitido:
        transacoes.append(
            {
                "descricao": "Nova despesa aprovada",
                "valor": f"-{nova_despesa}",
            }
        )
    else:
        print(
            "Despesa bloqueada. "
            f"Ela deixaria o saldo em R$ {saldo_projetado}."
        )

    exibir_relatorio(transacoes)


if __name__ == "__main__":
    main()

