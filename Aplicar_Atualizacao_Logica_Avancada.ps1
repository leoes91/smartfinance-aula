$ErrorActionPreference = "Stop"

$Projeto = Get-Location
$BackupDir = Join-Path $Projeto ".backup_logica_avancada"

Write-Host "Aplicando atualização de lógica avançada no SmartFinance AI..." -ForegroundColor Cyan

function Backup-Arquivo {
    param (
        [string]$Relativo
    )

    $Origem = Join-Path $Projeto $Relativo

    if (Test-Path $Origem) {
        $Destino = Join-Path $BackupDir $Relativo
        $DestinoPasta = Split-Path $Destino -Parent

        New-Item -ItemType Directory -Force -Path $DestinoPasta | Out-Null
        Copy-Item -Force $Origem $Destino

        Write-Host "Backup criado: $Relativo" -ForegroundColor DarkGray
    }
}

function Gravar-Arquivo {
    param (
        [string]$Relativo,
        [string]$Conteudo
    )

    $Destino = Join-Path $Projeto $Relativo
    $Pasta = Split-Path $Destino -Parent

    New-Item -ItemType Directory -Force -Path $Pasta | Out-Null
    Set-Content -Path $Destino -Value $Conteudo -Encoding UTF8

    Write-Host "Arquivo gravado: $Relativo" -ForegroundColor Green
}

Backup-Arquivo "core\views.py"
Backup-Arquivo "core\templates\core\dashboard.html"

$FinanceEngine = @'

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

'@

$Exercicio = @'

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

'@

Gravar-Arquivo "core\services\__init__.py" ""
Gravar-Arquivo "core\services\finance_engine.py" $FinanceEngine
Gravar-Arquivo "exercicios\aula_logica_avancada_smartfinance.py" $Exercicio

$ViewsPath = Join-Path $Projeto "core\views.py"

if (!(Test-Path $ViewsPath)) {
    throw "Arquivo core\views.py não encontrado. Execute este script na raiz do projeto."
}

$Views = Get-Content -Path $ViewsPath -Raw -Encoding UTF8

if ($Views -notmatch "services\.finance_engine") {
    $Views = $Views -replace "from \.models import Movimentacao, Categoria", "from .models import Movimentacao, Categoria`r`nfrom .services.finance_engine import (`r`n    calcular_resumo_financeiro,`r`n    calcular_saldo_simples,`r`n    classificar_saldo,`r`n    validar_despesa_com_saldo,`r`n)"
    Write-Host "Import do motor financeiro adicionado em core\views.py" -ForegroundColor Green
}

$OldCalcular = @'
            resultado = receita - despesa

            if resultado > 0:
                situacao = "positivo"
            elif resultado < 0:
                situacao = "negativo"
            else:
                situacao = "zero"
'@

$NewCalcular = @'
            resultado = calcular_saldo_simples(receita, despesa)
            situacao = classificar_saldo(resultado)
'@

if ($Views.Contains($OldCalcular)) {
    $Views = $Views.Replace($OldCalcular, $NewCalcular)
    Write-Host "Função calcular_financas atualizada." -ForegroundColor Green
}

$OldDashboard = @'
    receitas = movimentacoes.filter(tipo="receita")
    despesas = movimentacoes.filter(tipo="despesa")

    total_receitas = receitas.aggregate(total=Sum("valor"))["total"] or Decimal("0.00")
    total_despesas = despesas.aggregate(total=Sum("valor"))["total"] or Decimal("0.00")
    saldo_atual = total_receitas - total_despesas

    receitas_por_categoria = (
'@

$NewDashboard = @'
    receitas = movimentacoes.filter(tipo="receita")
    despesas = movimentacoes.filter(tipo="despesa")

    resumo_financeiro = calcular_resumo_financeiro(movimentacoes)

    total_receitas = resumo_financeiro["total_receitas"]
    total_despesas = resumo_financeiro["total_despesas"]
    saldo_atual = resumo_financeiro["saldo_atual"]

    receitas_por_categoria = (
'@

if ($Views.Contains($OldDashboard)) {
    $Views = $Views.Replace($OldDashboard, $NewDashboard)
    Write-Host "Dashboard passou a usar o motor financeiro." -ForegroundColor Green
}

$OldContext = @'
        "saldo_atual": saldo_atual,
        "receitas_por_categoria": receitas_por_categoria,
'@

$NewContext = @'
        "saldo_atual": saldo_atual,
        "status_caixa": resumo_financeiro["status_caixa"],
        "mensagem_status_caixa": resumo_financeiro["mensagem_status_caixa"],
        "classe_bootstrap": resumo_financeiro["classe_bootstrap"],
        "receitas_por_categoria": receitas_por_categoria,
'@

if ($Views.Contains($OldContext)) {
    $Views = $Views.Replace($OldContext, $NewContext)
    Write-Host "Contexto do status de caixa adicionado ao Dashboard." -ForegroundColor Green
}

$OldNova = @'
            tipo = categoria.tipo
            valor = converter_valor_brasileiro(request.POST.get("valor"))
            data = converter_data_formulario(request.POST.get("data"))

            Movimentacao.objects.create(
                usuario=request.user,
                descricao=descricao,
                tipo=tipo,
                categoria=categoria,
                valor=valor,
                data=data,
            )

            return redirect("listar_movimentacoes")
'@

$NewNova = @'
            tipo = categoria.tipo
            valor = abs(converter_valor_brasileiro(request.POST.get("valor")))
            data = converter_data_formulario(request.POST.get("data"))

            if tipo == "despesa":
                validacao = validar_despesa_com_saldo(
                    usuario=request.user,
                    valor_despesa=valor,
                )

                if not validacao["permitida"]:
                    erro = validacao["mensagem"]

                    contexto = {
                        "erro": erro,
                        "categorias": categorias,
                        "data_padrao": data_padrao,
                    }

                    return render(request, "core/nova_movimentacao.html", contexto)

            Movimentacao.objects.create(
                usuario=request.user,
                descricao=descricao,
                tipo=tipo,
                categoria=categoria,
                valor=valor,
                data=data,
            )

            return redirect("listar_movimentacoes")
'@

if ($Views.Contains($OldNova)) {
    $Views = $Views.Replace($OldNova, $NewNova)
    Write-Host "Bloqueio de despesa adicionado na criação de movimentação." -ForegroundColor Green
}

$OldEditar = @'
            movimentacao.descricao = request.POST.get("descricao")
            movimentacao.tipo = categoria.tipo
            movimentacao.categoria = categoria
            movimentacao.valor = converter_valor_brasileiro(request.POST.get("valor"))
            movimentacao.data = converter_data_formulario(request.POST.get("data"))
            movimentacao.save()

            return redirect("listar_movimentacoes")
'@

$NewEditar = @'
            novo_valor = abs(converter_valor_brasileiro(request.POST.get("valor")))
            nova_data = converter_data_formulario(request.POST.get("data"))

            if categoria.tipo == "despesa":
                validacao = validar_despesa_com_saldo(
                    usuario=request.user,
                    valor_despesa=novo_valor,
                    movimentacao_id_ignorar=movimentacao.id,
                )

                if not validacao["permitida"]:
                    erro = validacao["mensagem"]

                    contexto = {
                        "movimentacao": movimentacao,
                        "categorias": categorias,
                        "erro": erro,
                    }

                    return render(request, "core/editar_movimentacao.html", contexto)

            movimentacao.descricao = request.POST.get("descricao")
            movimentacao.tipo = categoria.tipo
            movimentacao.categoria = categoria
            movimentacao.valor = novo_valor
            movimentacao.data = nova_data
            movimentacao.save()

            return redirect("listar_movimentacoes")
'@

if ($Views.Contains($OldEditar)) {
    $Views = $Views.Replace($OldEditar, $NewEditar)
    Write-Host "Bloqueio de despesa adicionado na edição de movimentação." -ForegroundColor Green
}

Set-Content -Path $ViewsPath -Value $Views -Encoding UTF8

$DashboardPath = Join-Path $Projeto "core\templates\core\dashboard.html"

if (Test-Path $DashboardPath) {
    $Dashboard = Get-Content -Path $DashboardPath -Raw -Encoding UTF8

    if ($Dashboard -notmatch "Status do caixa") {
        $Alerta = @'

{% if status_caixa %}
    <div class="alert alert-{{ classe_bootstrap }} shadow-sm">
        <strong>Status do caixa:</strong> {{ status_caixa }} —
        {{ mensagem_status_caixa }}
    </div>
{% endif %}
'@

        $Dashboard = $Dashboard -replace "</div>\r?\n\r?\n<div class=`"row g-3`">", ("</div>" + $Alerta + "`r`n<div class=`"row g-3`">")
        Set-Content -Path $DashboardPath -Value $Dashboard -Encoding UTF8

        Write-Host "Alerta de status do caixa adicionado ao Dashboard." -ForegroundColor Green
    }
}

Write-Host ""
Write-Host "Atualização aplicada." -ForegroundColor Cyan
Write-Host "Agora rode:" -ForegroundColor Yellow
Write-Host "python manage.py check"
Write-Host "python manage.py runserver"
