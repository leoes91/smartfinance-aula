import json
from decimal import Decimal, InvalidOperation

from django.db.models import Sum
from django.shortcuts import render, redirect, get_object_or_404

from .models import Movimentacao, Categoria


def converter_valor_brasileiro(valor):
    if valor is None:
        raise ValueError("Valor inválido")

    valor = valor.strip()

    if not valor:
        raise ValueError("Valor inválido")

    valor = valor.replace(".", "")
    valor = valor.replace(",", ".")

    try:
        return Decimal(valor)
    except InvalidOperation:
        raise ValueError("Valor inválido")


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
            receita = converter_valor_brasileiro(request.POST.get("receita"))
            despesa = converter_valor_brasileiro(request.POST.get("despesa"))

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

    receitas_por_categoria = (
        Movimentacao.objects
        .filter(tipo="receita")
        .values("categoria__nome", "descricao")
        .annotate(total=Sum("valor"))
        .order_by("categoria__nome", "descricao")
    )

    despesas_por_categoria = (
        Movimentacao.objects
        .filter(tipo="despesa")
        .values("categoria__nome", "descricao")
        .annotate(total=Sum("valor"))
        .order_by("categoria__nome", "descricao")
    )

    receitas_grafico = (
        Movimentacao.objects
        .filter(tipo="receita")
        .values("categoria__nome")
        .annotate(total=Sum("valor"))
        .order_by("categoria__nome")
    )

    despesas_grafico = (
        Movimentacao.objects
        .filter(tipo="despesa")
        .values("categoria__nome")
        .annotate(total=Sum("valor"))
        .order_by("categoria__nome")
    )

    receitas_labels = [
        item["categoria__nome"] or "Sem categoria"
        for item in receitas_grafico
    ]

    receitas_valores = [
        float(item["total"])
        for item in receitas_grafico
    ]

    despesas_labels = [
        item["categoria__nome"] or "Sem categoria"
        for item in despesas_grafico
    ]

    despesas_valores = [
        float(item["total"])
        for item in despesas_grafico
    ]

    resumo_labels = ["Receitas", "Despesas", "Saldo"]
    resumo_valores = [
        float(total_receitas),
        float(total_despesas),
        float(saldo_atual),
    ]

    contexto = {
        "total_receitas": total_receitas,
        "total_despesas": total_despesas,
        "saldo_atual": saldo_atual,

        "receitas_por_categoria": receitas_por_categoria,
        "despesas_por_categoria": despesas_por_categoria,

        "receitas_labels": json.dumps(receitas_labels),
        "receitas_valores": json.dumps(receitas_valores),

        "despesas_labels": json.dumps(despesas_labels),
        "despesas_valores": json.dumps(despesas_valores),

        "resumo_labels": json.dumps(resumo_labels),
        "resumo_valores": json.dumps(resumo_valores),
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
    categorias = Categoria.objects.all().order_by("tipo", "nome")

    if request.method == "POST":
        try:
            descricao = request.POST.get("descricao")
            categoria_id = request.POST.get("categoria")
            categoria = get_object_or_404(Categoria, id=categoria_id)
            tipo = categoria.tipo
            valor = converter_valor_brasileiro(request.POST.get("valor"))

            Movimentacao.objects.create(
                descricao=descricao,
                tipo=tipo,
                categoria=categoria,
                valor=valor,
            )

            return redirect("listar_movimentacoes")

        except ValueError:
            erro = "Valor inválido. Informe um número válido."

    contexto = {
        "erro": erro,
        "categorias": categorias,
    }

    return render(request, "core/nova_movimentacao.html", contexto)


def editar_movimentacao(request, movimentacao_id):
    movimentacao = get_object_or_404(Movimentacao, id=movimentacao_id)
    categorias = Categoria.objects.all().order_by("tipo", "nome")
    erro = None

    if request.method == "POST":
        try:
            categoria_id = request.POST.get("categoria")
            categoria = get_object_or_404(Categoria, id=categoria_id)

            movimentacao.descricao = request.POST.get("descricao")
            movimentacao.tipo = categoria.tipo
            movimentacao.categoria = categoria
            movimentacao.valor = converter_valor_brasileiro(request.POST.get("valor"))
            movimentacao.save()

            return redirect("listar_movimentacoes")

        except ValueError:
            erro = "Valor inválido. Informe um número válido."

    contexto = {
        "movimentacao": movimentacao,
        "categorias": categorias,
        "erro": erro,
    }

    return render(request, "core/editar_movimentacao.html", contexto)


def excluir_movimentacao(request, movimentacao_id):
    movimentacao = get_object_or_404(Movimentacao, id=movimentacao_id)

    if request.method == "POST":
        movimentacao.delete()
        return redirect("listar_movimentacoes")

    contexto = {
        "movimentacao": movimentacao,
    }

    return render(request, "core/excluir_movimentacao.html", contexto)