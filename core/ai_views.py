import re
from calendar import monthrange
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.contrib.auth.decorators import login_required
from django.db.models import Count, Max, Sum
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import Movimentacao


def subtrair_meses(data, quantidade_meses):
    mes = data.month - quantidade_meses
    ano = data.year

    while mes <= 0:
        mes += 12
        ano -= 1

    ultimo_dia_do_mes = monthrange(ano, mes)[1]
    dia = min(data.day, ultimo_dia_do_mes)

    return data.replace(year=ano, month=mes, day=dia)


def aplicar_periodo_ia(queryset, periodo):
    hoje = timezone.localdate()

    if periodo == "mes_atual":
        return queryset.filter(data__year=hoje.year, data__month=hoje.month)

    if periodo == "ultimos_3_meses":
        inicio = subtrair_meses(hoje, 3)
        return queryset.filter(data__gte=inicio, data__lte=hoje)

    if periodo == "ultimos_6_meses":
        inicio = subtrair_meses(hoje, 6)
        return queryset.filter(data__gte=inicio, data__lte=hoje)

    if periodo == "ultimos_1_ano":
        inicio = subtrair_meses(hoje, 12)
        return queryset.filter(data__gte=inicio, data__lte=hoje)

    return queryset


def formatar_moeda(valor):
    if valor is None:
        valor = Decimal("0.00")

    valor = Decimal(valor)
    texto = f"{valor:,.2f}"
    texto = texto.replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {texto}"


def extrair_percentual(texto):
    resultado = re.search(r"(\d+(?:[,.]\d+)?)\s*%", texto)

    if not resultado:
        return Decimal("10")

    percentual_texto = resultado.group(1).replace(",", ".")

    try:
        return Decimal(percentual_texto)
    except InvalidOperation:
        return Decimal("10")


def extrair_meta_financeira(texto):
    padroes = [
        r"r\$\s*(\d+(?:[.,]\d{3})*(?:[,.]\d{2})?)",
        r"sobrar\s+(\d+(?:[.,]\d{3})*(?:[,.]\d{2})?)",
        r"economizar\s+(\d+(?:[.,]\d{3})*(?:[,.]\d{2})?)",
    ]

    for padrao in padroes:
        resultado = re.search(padrao, texto, flags=re.IGNORECASE)

        if resultado:
            valor = resultado.group(1)
            valor = valor.replace(".", "").replace(",", ".")

            try:
                return Decimal(valor)
            except InvalidOperation:
                pass

    return None


def buscar_categoria_no_texto(texto, despesas_por_categoria):
    texto = texto.lower()

    for item in despesas_por_categoria:
        nome = item["categoria__nome"] or "sem categoria"

        if nome.lower() in texto:
            return item

    return None


def obter_resumo_financeiro(movimentacoes):
    receitas = movimentacoes.filter(tipo="receita")
    despesas = movimentacoes.filter(tipo="despesa")

    total_receitas = receitas.aggregate(total=Sum("valor"))["total"] or Decimal("0.00")
    total_despesas = despesas.aggregate(total=Sum("valor"))["total"] or Decimal("0.00")
    saldo = total_receitas - total_despesas

    maior_despesa = despesas.order_by("-valor").first()
    maior_receita = receitas.order_by("-valor").first()

    despesas_por_categoria = (
        despesas
        .values("categoria__nome")
        .annotate(
            total=Sum("valor"),
            quantidade=Count("id"),
            maior_valor=Max("valor"),
        )
        .order_by("-total")
    )

    receitas_por_categoria = (
        receitas
        .values("categoria__nome")
        .annotate(
            total=Sum("valor"),
            quantidade=Count("id"),
            maior_valor=Max("valor"),
        )
        .order_by("-total")
    )

    return {
        "receitas": receitas,
        "despesas": despesas,
        "total_receitas": total_receitas,
        "total_despesas": total_despesas,
        "saldo": saldo,
        "total_movimentacoes": movimentacoes.count(),
        "maior_despesa": maior_despesa,
        "maior_receita": maior_receita,
        "despesas_por_categoria": despesas_por_categoria,
        "receitas_por_categoria": receitas_por_categoria,
    }


def gerar_insights_financeiros(movimentacoes):
    insights = []
    alertas = []
    sugestoes = []

    resumo = obter_resumo_financeiro(movimentacoes)

    total_receitas = resumo["total_receitas"]
    total_despesas = resumo["total_despesas"]
    saldo = resumo["saldo"]
    total_movimentacoes = resumo["total_movimentacoes"]
    maior_despesa = resumo["maior_despesa"]
    maior_receita = resumo["maior_receita"]
    despesas_por_categoria = resumo["despesas_por_categoria"]

    categoria_mais_cara = despesas_por_categoria.first()

    if total_movimentacoes == 0:
        insights.append("Ainda não existem movimentações suficientes para análise.")
        sugestoes.append("Cadastre movimentações manualmente ou importe um extrato para a IA gerar uma análise melhor.")

    else:
        insights.append(
            f"Foram analisadas {total_movimentacoes} movimentações."
        )

        if saldo > 0:
            insights.append("O período analisado fechou com saldo positivo.")
        elif saldo < 0:
            insights.append("O período analisado fechou com saldo negativo.")
            alertas.append("As despesas ficaram acima das receitas no período analisado.")
        else:
            insights.append("O período analisado ficou zerado, sem sobra financeira.")

        if total_receitas > 0:
            percentual_despesas = (total_despesas / total_receitas) * Decimal("100")

            if percentual_despesas >= Decimal("90"):
                alertas.append(
                    "As despesas consumiram mais de 90% das receitas. Isso indica pouca margem de segurança financeira."
                )

            elif percentual_despesas >= Decimal("70"):
                alertas.append(
                    "As despesas consumiram mais de 70% das receitas. É um ponto de atenção."
                )

            else:
                insights.append("A relação entre receitas e despesas está em uma faixa mais confortável.")

        if maior_despesa:
            insights.append(
                f"A maior despesa individual foi '{maior_despesa.descricao}', no valor de {formatar_moeda(maior_despesa.valor)}."
            )

        if maior_receita:
            insights.append(
                f"A maior receita individual foi '{maior_receita.descricao}', no valor de {formatar_moeda(maior_receita.valor)}."
            )

        if categoria_mais_cara:
            nome_categoria = categoria_mais_cara["categoria__nome"] or "Sem categoria"
            total_categoria = categoria_mais_cara["total"] or Decimal("0.00")
            economia_10 = total_categoria * Decimal("0.10")

            insights.append(
                f"A categoria com maior volume de despesas foi '{nome_categoria}', somando {formatar_moeda(total_categoria)}."
            )

            sugestoes.append(
                f"Uma redução de 10% na categoria '{nome_categoria}' poderia economizar aproximadamente {formatar_moeda(economia_10)}."
            )

        if total_despesas > 0:
            sugestoes.append(
                "Revise as maiores despesas do período e veja se alguma delas pode ser reduzida, renegociada ou eliminada."
            )

        if not alertas and total_movimentacoes > 0:
            sugestoes.append(
                "O período não apresentou alerta crítico. Ainda assim, acompanhe os gastos por categoria para manter controle."
            )

    return resumo, insights, alertas, sugestoes


def responder_pergunta_financeira(pergunta, movimentacoes):
    texto = pergunta.lower().strip()
    resumo = obter_resumo_financeiro(movimentacoes)

    total_receitas = resumo["total_receitas"]
    total_despesas = resumo["total_despesas"]
    saldo = resumo["saldo"]
    maior_despesa = resumo["maior_despesa"]
    maior_receita = resumo["maior_receita"]
    despesas_por_categoria = list(resumo["despesas_por_categoria"])
    receitas_por_categoria = list(resumo["receitas_por_categoria"])

    if resumo["total_movimentacoes"] == 0:
        return (
            "Ainda não encontrei movimentações suficientes para responder. "
            "Cadastre movimentações ou importe um extrato primeiro."
        )

    if "resumo" in texto or "situação" in texto or "situacao" in texto or "como estou" in texto:
        return (
            f"Seu resumo financeiro no período analisado é: "
            f"receitas de {formatar_moeda(total_receitas)}, "
            f"despesas de {formatar_moeda(total_despesas)} "
            f"e saldo de {formatar_moeda(saldo)}."
        )

    if "saldo" in texto:
        if saldo > 0:
            return f"Seu saldo no período analisado está positivo em {formatar_moeda(saldo)}."

        if saldo < 0:
            return f"Seu saldo no período analisado está negativo em {formatar_moeda(abs(saldo))}."

        return "Seu saldo no período analisado está zerado."

    if "maior despesa" in texto or "maior gasto" in texto:
        if maior_despesa:
            categoria = maior_despesa.categoria.nome if maior_despesa.categoria else "Sem categoria"

            return (
                f"Sua maior despesa foi '{maior_despesa.descricao}', "
                f"na categoria '{categoria}', "
                f"no valor de {formatar_moeda(maior_despesa.valor)}."
            )

        return "Não encontrei despesas no período analisado."

    if "maior receita" in texto:
        if maior_receita:
            return (
                f"Sua maior receita foi '{maior_receita.descricao}', "
                f"no valor de {formatar_moeda(maior_receita.valor)}."
            )

        return "Não encontrei receitas no período analisado."

    if "gasto mais" in texto or "gastando mais" in texto or "mais gasto" in texto:
        if despesas_por_categoria:
            categoria = despesas_por_categoria[0]
            nome = categoria["categoria__nome"] or "Sem categoria"
            total = categoria["total"] or Decimal("0.00")
            quantidade = categoria["quantidade"]

            return (
                f"Você está gastando mais na categoria '{nome}', "
                f"com {quantidade} movimentação(ões), totalizando {formatar_moeda(total)}."
            )

        return "Não encontrei despesas no período analisado."

    if "categoria" in texto and ("reduzir" in texto or "cortar" in texto or "economizar" in texto):
        percentual = extrair_percentual(texto)
        categoria_especifica = buscar_categoria_no_texto(texto, despesas_por_categoria)

        if categoria_especifica:
            nome = categoria_especifica["categoria__nome"] or "Sem categoria"
            total = categoria_especifica["total"] or Decimal("0.00")
        elif despesas_por_categoria:
            categoria_especifica = despesas_por_categoria[0]
            nome = categoria_especifica["categoria__nome"] or "Sem categoria"
            total = categoria_especifica["total"] or Decimal("0.00")
        else:
            return "Não encontrei despesas por categoria no período analisado."

        economia = total * (percentual / Decimal("100"))

        return (
            f"Se você reduzir {percentual}% da categoria '{nome}', "
            f"a economia estimada será de {formatar_moeda(economia)}."
        )

    if "cortar" in texto or "reduzir" in texto or "economizo" in texto or "economizar" in texto:
        percentual = extrair_percentual(texto)
        categoria_especifica = buscar_categoria_no_texto(texto, despesas_por_categoria)

        if categoria_especifica:
            nome = categoria_especifica["categoria__nome"] or "Sem categoria"
            total = categoria_especifica["total"] or Decimal("0.00")
            economia = total * (percentual / Decimal("100"))

            return (
                f"Cortando {percentual}% da categoria '{nome}', "
                f"você economizaria aproximadamente {formatar_moeda(economia)}."
            )

        economia_total = total_despesas * (percentual / Decimal("100"))

        return (
            f"Cortando {percentual}% do total de despesas do período, "
            f"você economizaria aproximadamente {formatar_moeda(economia_total)}."
        )

    if "sobrar" in texto or "plano" in texto or "meta" in texto:
        meta = extrair_meta_financeira(texto)

        if meta is None:
            meta = Decimal("1000.00")

        falta = meta - saldo

        if falta <= 0:
            return (
                f"Boa. Pelo período analisado, você já está alcançando a meta de sobra de "
                f"{formatar_moeda(meta)}. Seu saldo atual é {formatar_moeda(saldo)}."
            )

        if not despesas_por_categoria:
            return (
                f"Para sobrar {formatar_moeda(meta)}, falta melhorar o saldo em "
                f"{formatar_moeda(falta)}, mas não encontrei despesas categorizadas para sugerir cortes."
            )

        categoria = despesas_por_categoria[0]
        nome = categoria["categoria__nome"] or "Sem categoria"
        total_categoria = categoria["total"] or Decimal("0.00")

        percentual_necessario = Decimal("0.00")

        if total_categoria > 0:
            percentual_necessario = (falta / total_categoria) * Decimal("100")

        if percentual_necessario <= 100:
            return (
                f"Para sobrar {formatar_moeda(meta)}, você precisa melhorar seu saldo em "
                f"{formatar_moeda(falta)}. O primeiro ponto de ação seria a categoria '{nome}', "
                f"que soma {formatar_moeda(total_categoria)}. "
                f"Uma redução aproximada de {percentual_necessario:.1f}% nessa categoria já cobriria essa diferença."
            )

        return (
            f"Para sobrar {formatar_moeda(meta)}, você precisa melhorar seu saldo em "
            f"{formatar_moeda(falta)}. Só cortar a categoria '{nome}' talvez não seja suficiente, "
            f"porque ela soma {formatar_moeda(total_categoria)}. O ideal é combinar cortes nas maiores categorias."
        )

    if "receita" in texto or "ganho" in texto or "entrada" in texto:
        if receitas_por_categoria:
            categoria = receitas_por_categoria[0]
            nome = categoria["categoria__nome"] or "Sem categoria"
            total = categoria["total"] or Decimal("0.00")

            return (
                f"Sua principal fonte de receita no período foi '{nome}', "
                f"somando {formatar_moeda(total)}. O total geral de receitas foi {formatar_moeda(total_receitas)}."
            )

        return "Não encontrei receitas no período analisado."

    if "despesa" in texto or "gasto" in texto:
        if despesas_por_categoria:
            categoria = despesas_por_categoria[0]
            nome = categoria["categoria__nome"] or "Sem categoria"
            total = categoria["total"] or Decimal("0.00")

            return (
                f"O total de despesas no período foi {formatar_moeda(total_despesas)}. "
                f"A maior categoria de despesa foi '{nome}', com {formatar_moeda(total)}."
            )

        return "Não encontrei despesas no período analisado."

    return (
        "Ainda não sei responder essa pergunta com precisão. "
        "Tente perguntar algo como: 'Onde estou gastando mais?', "
        "'Quanto economizo se cortar 15%?', "
        "'Qual minha maior despesa?' ou "
        "'Me dê um plano para sobrar R$ 1000 por mês'."
    )


@login_required(login_url="login")
def assistente_ia(request):
    periodo = request.GET.get("periodo", "ultimos_6_meses")

    movimentacoes = (
        Movimentacao.objects
        .filter(usuario=request.user)
        .select_related("categoria")
    )

    movimentacoes = aplicar_periodo_ia(movimentacoes, periodo)

    resumo, insights, alertas, sugestoes = gerar_insights_financeiros(movimentacoes)

    ultimas_movimentacoes = movimentacoes.order_by("-data", "-id")[:10]

    contexto = {
        "periodo": periodo,
        "resumo": resumo,
        "insights": insights,
        "alertas": alertas,
        "sugestoes": sugestoes,
        "ultimas_movimentacoes": ultimas_movimentacoes,
    }

    return render(request, "core/assistente_ia.html", contexto)


@login_required(login_url="login")
def chat_ia(request):
    periodo = request.POST.get("periodo") or request.GET.get("periodo", "ultimos_6_meses")
    pergunta = ""
    resposta = None

    historico = request.session.get("chat_ia_historico", [])

    movimentacoes = (
        Movimentacao.objects
        .filter(usuario=request.user)
        .select_related("categoria")
    )

    movimentacoes = aplicar_periodo_ia(movimentacoes, periodo)

    resumo = obter_resumo_financeiro(movimentacoes)

    if request.method == "POST":
        acao = request.POST.get("acao")

        if acao == "limpar":
            request.session["chat_ia_historico"] = []
            return render(
                request,
                "core/chat_ia.html",
                {
                    "periodo": periodo,
                    "pergunta": "",
                    "resposta": None,
                    "historico": [],
                    "resumo": resumo,
                },
            )

        pergunta = request.POST.get("pergunta", "").strip()

        if pergunta:
            resposta = responder_pergunta_financeira(pergunta, movimentacoes)

            historico.append(
                {
                    "pergunta": pergunta,
                    "resposta": resposta,
                }
            )

            historico = historico[-10:]
            request.session["chat_ia_historico"] = historico
            request.session.modified = True

    contexto = {
        "periodo": periodo,
        "pergunta": pergunta,
        "resposta": resposta,
        "historico": historico,
        "resumo": resumo,
    }

    return render(request, "core/chat_ia.html", contexto)


@login_required(login_url="login")
@require_POST
def chat_ia_responder(request):
    periodo = request.POST.get("periodo", "ultimos_6_meses")
    pergunta = request.POST.get("pergunta", "").strip()

    if not pergunta:
        return JsonResponse(
            {
                "erro": "Informe uma pergunta para a IA."
            },
            status=400,
        )

    movimentacoes = (
        Movimentacao.objects
        .filter(usuario=request.user)
        .select_related("categoria")
    )

    movimentacoes = aplicar_periodo_ia(movimentacoes, periodo)

    resposta = responder_pergunta_financeira(pergunta, movimentacoes)

    historico = request.session.get("chat_ia_historico", [])

    historico.append(
        {
            "pergunta": pergunta,
            "resposta": resposta,
        }
    )

    historico = historico[-10:]
    request.session["chat_ia_historico"] = historico
    request.session.modified = True

    return JsonResponse(
        {
            "pergunta": pergunta,
            "resposta": resposta,
        }
    )