from django.shortcuts import render, redirect
from .models import Movimentacao



def home(request):
    return render(request, "core/home.html")


def calcular_financas(request):
    resultado = None
    nome = None
    situacao = None
    erro = None

    if request.method == "POST":
        try:
            nome = request.POST.get("nome")
            receita = float(request.POST.get("receita"))
            despesa = float(request.POST.get("despesa"))

            resultado = receita - despesa

            if resultado > 0:
                situacao = "positivo"
            elif resultado < 0:
                situacao = "negativo"
            else:
                situacao = "zero"

        except ValueError:
            erro = "Valor digitado inválido. Por favor, informe números válidos."

    contexto = {
        "nome": nome,
        "resultado": resultado,
        "situacao": situacao,
        "erro": erro,
    }

    return render(request, "core/calcular_financas.html", contexto)


def dashboard(request):
    receitas = Movimentacao.objects.filter(tipo="receita")
    despesas = Movimentacao.objects.filter(tipo="despesa")

    total_receitas = sum(item.valor for item in receitas)
    total_despesas = sum(item.valor for item in despesas)
    saldo_atual = total_receitas - total_despesas

    contexto = {
        "total_receitas": total_receitas,
        "total_despesas": total_despesas,
        "saldo_atual": saldo_atual,
    }

    return render(request, "core/dashboard.html", contexto)
def listar_movimentacoes(request):
    movimentacoes = Movimentacao.objects.all().order_by("-data", "-id")

    contexto = {
        "movimentacoes": movimentacoes,
    }

    return render(request, "core/listar_movimentacoes.html", contexto)
def nova_movimentacao(request):
    erro = None

    if request.method == "POST":
        try:
            descricao = request.POST.get("descricao")
            tipo = request.POST.get("tipo")
            valor = request.POST.get("valor")

            Movimentacao.objects.create(
                descricao=descricao,
                tipo=tipo,
                valor=valor,
            )

            return redirect("listar_movimentacoes")

        except ValueError:
            erro = "Valor inválido. Informe um número válido."

    contexto = {
        "erro": erro,
    }

    return render(request, "core/nova_movimentacao.html", contexto)