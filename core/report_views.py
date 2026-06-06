import csv
from calendar import monthrange
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone

from .models import Categoria, Movimentacao


def categorias_disponiveis(usuario):
    return Categoria.objects.filter(
        Q(usuario=usuario) | Q(usuario__isnull=True)
    )


def subtrair_meses(data, quantidade_meses):
    mes = data.month - quantidade_meses
    ano = data.year

    while mes <= 0:
        mes += 12
        ano -= 1

    ultimo_dia_do_mes = monthrange(ano, mes)[1]
    dia = min(data.day, ultimo_dia_do_mes)

    return data.replace(year=ano, month=mes, day=dia)


def aplicar_filtros_relatorio(request):
    hoje = timezone.localdate()

    periodo = request.GET.get("periodo", "todos")
    tipo = request.GET.get("tipo", "todos")
    categoria_id = request.GET.get("categoria", "")
    data_inicio = request.GET.get("data_inicio", "")
    data_fim = request.GET.get("data_fim", "")

    movimentacoes = (
        Movimentacao.objects
        .filter(usuario=request.user)
        .select_related("categoria")
    )

    if periodo == "mes_atual":
        movimentacoes = movimentacoes.filter(
            data__year=hoje.year,
            data__month=hoje.month,
        )

    elif periodo == "ano_atual":
        movimentacoes = movimentacoes.filter(
            data__year=hoje.year,
        )

    elif periodo == "ultimos_7":
        inicio = hoje - timedelta(days=6)
        movimentacoes = movimentacoes.filter(data__gte=inicio, data__lte=hoje)

    elif periodo == "ultimos_30":
        inicio = hoje - timedelta(days=29)
        movimentacoes = movimentacoes.filter(data__gte=inicio, data__lte=hoje)

    elif periodo == "ultimos_3_meses":
        inicio = subtrair_meses(hoje, 3)
        movimentacoes = movimentacoes.filter(data__gte=inicio, data__lte=hoje)

    elif periodo == "ultimos_6_meses":
        inicio = subtrair_meses(hoje, 6)
        movimentacoes = movimentacoes.filter(data__gte=inicio, data__lte=hoje)

    elif periodo == "ultimos_1_ano":
        inicio = subtrair_meses(hoje, 12)
        movimentacoes = movimentacoes.filter(data__gte=inicio, data__lte=hoje)

    elif periodo == "ultimos_5_anos":
        inicio = subtrair_meses(hoje, 60)
        movimentacoes = movimentacoes.filter(data__gte=inicio, data__lte=hoje)

    elif periodo == "ultimos_10_anos":
        inicio = subtrair_meses(hoje, 120)
        movimentacoes = movimentacoes.filter(data__gte=inicio, data__lte=hoje)

    elif periodo == "personalizado":
        if data_inicio:
            movimentacoes = movimentacoes.filter(data__gte=data_inicio)

        if data_fim:
            movimentacoes = movimentacoes.filter(data__lte=data_fim)

    if tipo in ["receita", "despesa"]:
        movimentacoes = movimentacoes.filter(tipo=tipo)

    if categoria_id:
        movimentacoes = movimentacoes.filter(categoria_id=categoria_id)

    filtros = {
        "periodo": periodo,
        "tipo": tipo,
        "categoria": categoria_id,
        "data_inicio": data_inicio,
        "data_fim": data_fim,
    }

    return movimentacoes, filtros


@login_required(login_url="login")
def relatorios(request):
    movimentacoes, filtros = aplicar_filtros_relatorio(request)

    movimentacoes = movimentacoes.order_by("-data", "-id")

    receitas = movimentacoes.filter(tipo="receita")
    despesas = movimentacoes.filter(tipo="despesa")

    total_receitas = receitas.aggregate(total=Sum("valor"))["total"] or Decimal("0.00")
    total_despesas = despesas.aggregate(total=Sum("valor"))["total"] or Decimal("0.00")
    saldo = total_receitas - total_despesas
    total_movimentacoes = movimentacoes.count()

    resumo_por_categoria = (
        movimentacoes
        .values("tipo", "categoria__nome")
        .annotate(
            total=Sum("valor"),
            quantidade=Count("id"),
        )
        .order_by("tipo", "categoria__nome")
    )

    categorias = categorias_disponiveis(request.user).order_by("tipo", "nome")

    contexto = {
        "filtros": filtros,
        "categorias": categorias,
        "movimentacoes": movimentacoes,
        "resumo_por_categoria": resumo_por_categoria,
        "total_receitas": total_receitas,
        "total_despesas": total_despesas,
        "saldo": saldo,
        "total_movimentacoes": total_movimentacoes,
    }

    return render(request, "core/relatorios.html", contexto)


@login_required(login_url="login")
def exportar_relatorio_csv(request):
    movimentacoes, filtros = aplicar_filtros_relatorio(request)

    movimentacoes = (
        movimentacoes
        .select_related("categoria")
        .order_by("-data", "-id")
    )

    response = HttpResponse(content_type="text/csv; charset=utf-8-sig")
    response["Content-Disposition"] = 'attachment; filename="smartfinance_relatorio.csv"'
    response.write("\ufeff")

    writer = csv.writer(response, delimiter=";")
    writer.writerow([
        "data",
        "descricao",
        "categoria",
        "tipo",
        "valor",
        "origem_importacao",
        "importado_em",
    ])

    for item in movimentacoes:
        categoria = item.categoria.nome if item.categoria else ""
        valor = str(item.valor).replace(".", ",")
        importado_em = item.importado_em.strftime("%d/%m/%Y %H:%M") if item.importado_em else ""

        writer.writerow([
            item.data.strftime("%d/%m/%Y"),
            item.descricao,
            categoria,
            item.tipo,
            valor,
            item.origem_importacao or "",
            importado_em,
        ])

    return response