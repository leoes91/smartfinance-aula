import json
from calendar import monthrange
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation

from django.contrib.auth import authenticate, login as auth_login, logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone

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


def converter_data_formulario(valor):
    if not valor:
        return timezone.localdate()

    try:
        return datetime.strptime(valor, "%Y-%m-%d").date()
    except ValueError:
        raise ValueError("Data inválida")


def subtrair_meses(data, quantidade_meses):
    mes = data.month - quantidade_meses
    ano = data.year

    while mes <= 0:
        mes += 12
        ano -= 1

    ultimo_dia_do_mes = monthrange(ano, mes)[1]
    dia = min(data.day, ultimo_dia_do_mes)

    return data.replace(year=ano, month=mes, day=dia)


def aplicar_filtro_periodo(queryset, periodo):
    hoje = timezone.localdate()

    if periodo == "mes_atual":
        return queryset.filter(data__year=hoje.year, data__month=hoje.month)

    if periodo == "ano_atual":
        return queryset.filter(data__year=hoje.year)

    if periodo == "ultimos_7":
        data_inicio = hoje - timedelta(days=6)
        return queryset.filter(data__gte=data_inicio, data__lte=hoje)

    if periodo == "ultimos_30":
        data_inicio = hoje - timedelta(days=29)
        return queryset.filter(data__gte=data_inicio, data__lte=hoje)

    if periodo == "ultimos_3_meses":
        data_inicio = subtrair_meses(hoje, 3)
        return queryset.filter(data__gte=data_inicio, data__lte=hoje)

    if periodo == "ultimos_6_meses":
        data_inicio = subtrair_meses(hoje, 6)
        return queryset.filter(data__gte=data_inicio, data__lte=hoje)

    if periodo == "ultimos_1_ano":
        data_inicio = subtrair_meses(hoje, 12)
        return queryset.filter(data__gte=data_inicio, data__lte=hoje)

    if periodo == "ultimos_5_anos":
        data_inicio = subtrair_meses(hoje, 60)
        return queryset.filter(data__gte=data_inicio, data__lte=hoje)

    if periodo == "ultimos_10_anos":
        data_inicio = subtrair_meses(hoje, 120)
        return queryset.filter(data__gte=data_inicio, data__lte=hoje)

    return queryset


def home(request):
    return render(request, "core/home.html")


def login_usuario(request):
    erro = None

    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")

        usuario = authenticate(
            request,
            username=username,
            password=password,
        )

        if usuario is not None:
            auth_login(request, usuario)
            return redirect("dashboard")

        erro = "Usuário ou senha inválidos."

    contexto = {
        "erro": erro,
    }

    return render(request, "core/login.html", contexto)


def logout_usuario(request):
    auth_logout(request)
    return redirect("home")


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


@login_required(login_url="login")
def dashboard(request):
    periodo = request.GET.get("periodo", "todos")

    movimentacoes = Movimentacao.objects.all()
    movimentacoes = aplicar_filtro_periodo(movimentacoes, periodo)

    receitas = movimentacoes.filter(tipo="receita")
    despesas = movimentacoes.filter(tipo="despesa")

    total_receitas = receitas.aggregate(total=Sum("valor"))["total"] or Decimal("0.00")
    total_despesas = despesas.aggregate(total=Sum("valor"))["total"] or Decimal("0.00")
    saldo_atual = total_receitas - total_despesas

    receitas_por_categoria = (
        receitas
        .values("categoria__nome", "descricao")
        .annotate(total=Sum("valor"))
        .order_by("categoria__nome", "descricao")
    )

    despesas_por_categoria = (
        despesas
        .values("categoria__nome", "descricao")
        .annotate(total=Sum("valor"))
        .order_by("categoria__nome", "descricao")
    )

    receitas_grafico = (
        receitas
        .values("categoria__nome")
        .annotate(total=Sum("valor"))
        .order_by("categoria__nome")
    )

    despesas_grafico = (
        despesas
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
        "periodo_selecionado": periodo,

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


@login_required(login_url="login")
def listar_movimentacoes(request):
    movimentacoes = Movimentacao.objects.all().order_by("-data", "-id")

    contexto = {
        "movimentacoes": movimentacoes,
    }

    return render(request, "core/listar_movimentacoes.html", contexto)


@login_required(login_url="login")
def nova_movimentacao(request):
    erro = None
    categorias = Categoria.objects.all().order_by("tipo", "nome")
    data_padrao = timezone.localdate()

    if request.method == "POST":
        try:
            descricao = request.POST.get("descricao")
            categoria_id = request.POST.get("categoria")
            categoria = get_object_or_404(Categoria, id=categoria_id)
            tipo = categoria.tipo
            valor = converter_valor_brasileiro(request.POST.get("valor"))
            data = converter_data_formulario(request.POST.get("data"))

            Movimentacao.objects.create(
                descricao=descricao,
                tipo=tipo,
                categoria=categoria,
                valor=valor,
                data=data,
            )

            return redirect("listar_movimentacoes")

        except ValueError:
            erro = "Valor ou data inválida. Verifique os dados informados."

    contexto = {
        "erro": erro,
        "categorias": categorias,
        "data_padrao": data_padrao,
    }

    return render(request, "core/nova_movimentacao.html", contexto)


@login_required(login_url="login")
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
            movimentacao.data = converter_data_formulario(request.POST.get("data"))
            movimentacao.save()

            return redirect("listar_movimentacoes")

        except ValueError:
            erro = "Valor ou data inválida. Verifique os dados informados."

    contexto = {
        "movimentacao": movimentacao,
        "categorias": categorias,
        "erro": erro,
    }

    return render(request, "core/editar_movimentacao.html", contexto)


@login_required(login_url="login")
def excluir_movimentacao(request, movimentacao_id):
    movimentacao = get_object_or_404(Movimentacao, id=movimentacao_id)

    if request.method == "POST":
        movimentacao.delete()
        return redirect("listar_movimentacoes")

    contexto = {
        "movimentacao": movimentacao,
    }

    return render(request, "core/excluir_movimentacao.html", contexto)