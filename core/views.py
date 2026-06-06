import json
from calendar import monthrange
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation

from django.contrib.auth import authenticate, login as auth_login, logout as auth_logout
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.models import User
from django.db.models import Sum
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone

from .models import Movimentacao, Categoria


def usuario_pode_gerenciar_usuarios(user):
    return user.is_authenticated and (user.is_staff or user.is_superuser)


def usuarios_gerenciaveis_por(usuario_logado):
    if usuario_logado.is_superuser:
        return User.objects.all()

    return User.objects.filter(is_superuser=False, is_staff=False)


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

    movimentacoes = Movimentacao.objects.filter(usuario=request.user)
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
    movimentacoes = (
        Movimentacao.objects
        .filter(usuario=request.user)
        .order_by("-data", "-id")
    )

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
                usuario=request.user,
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
    movimentacao = get_object_or_404(
        Movimentacao,
        id=movimentacao_id,
        usuario=request.user,
    )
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
    movimentacao = get_object_or_404(
        Movimentacao,
        id=movimentacao_id,
        usuario=request.user,
    )

    if request.method == "POST":
        movimentacao.delete()
        return redirect("listar_movimentacoes")

    contexto = {
        "movimentacao": movimentacao,
    }

    return render(request, "core/excluir_movimentacao.html", contexto)


@user_passes_test(usuario_pode_gerenciar_usuarios, login_url="dashboard")
def listar_usuarios(request):
    usuarios = usuarios_gerenciaveis_por(request.user).order_by(
        "-is_superuser",
        "-is_staff",
        "username",
    )

    contexto = {
        "usuarios": usuarios,
    }

    return render(request, "core/listar_usuarios.html", contexto)


@user_passes_test(usuario_pode_gerenciar_usuarios, login_url="dashboard")
def novo_usuario(request):
    erro = None

    if request.method == "POST":
        username = request.POST.get("username")
        first_name = request.POST.get("first_name")
        last_name = request.POST.get("last_name")
        email = request.POST.get("email")
        password1 = request.POST.get("password1")
        password2 = request.POST.get("password2")
        perfil = request.POST.get("perfil")

        if not username:
            erro = "Informe o nome de usuário."

        elif User.objects.filter(username=username).exists():
            erro = "Já existe um usuário com esse nome."

        elif not password1 or not password2:
            erro = "Informe e confirme a senha."

        elif password1 != password2:
            erro = "As senhas não conferem."

        elif perfil == "admin" and not request.user.is_superuser:
            erro = "Somente o dono/root pode criar outro administrador."

        else:
            is_staff = perfil == "admin"

            User.objects.create_user(
                username=username,
                first_name=first_name,
                last_name=last_name,
                email=email,
                password=password1,
                is_staff=is_staff,
                is_superuser=False,
                is_active=True,
            )

            return redirect("listar_usuarios")

    contexto = {
        "erro": erro,
    }

    return render(request, "core/novo_usuario.html", contexto)


@user_passes_test(usuario_pode_gerenciar_usuarios, login_url="dashboard")
def editar_usuario(request, usuario_id):
    usuario_alvo = get_object_or_404(
        usuarios_gerenciaveis_por(request.user),
        id=usuario_id,
    )

    erro = None

    if request.method == "POST":
        username = request.POST.get("username")
        first_name = request.POST.get("first_name")
        last_name = request.POST.get("last_name")
        email = request.POST.get("email")
        perfil = request.POST.get("perfil")
        password1 = request.POST.get("password1")
        password2 = request.POST.get("password2")

        if not username:
            erro = "Informe o nome de usuário."

        elif User.objects.filter(username=username).exclude(id=usuario_alvo.id).exists():
            erro = "Já existe outro usuário com esse nome."

        elif password1 or password2:
            if password1 != password2:
                erro = "As senhas não conferem."

        if erro is None:
            usuario_alvo.username = username
            usuario_alvo.first_name = first_name
            usuario_alvo.last_name = last_name
            usuario_alvo.email = email

            if usuario_alvo.is_superuser:
                usuario_alvo.is_staff = True

            elif request.user.is_superuser:
                usuario_alvo.is_staff = perfil == "admin"

            else:
                usuario_alvo.is_staff = False

            if password1:
                usuario_alvo.set_password(password1)

            usuario_alvo.save()

            return redirect("listar_usuarios")

    contexto = {
        "usuario_alvo": usuario_alvo,
        "erro": erro,
    }

    return render(request, "core/editar_usuario.html", contexto)


@user_passes_test(usuario_pode_gerenciar_usuarios, login_url="dashboard")
def alterar_status_usuario(request, usuario_id, acao):
    usuario_alvo = get_object_or_404(
        usuarios_gerenciaveis_por(request.user),
        id=usuario_id,
    )

    erro = None

    if usuario_alvo == request.user:
        erro = "Você não pode alterar o status do próprio usuário."

    elif usuario_alvo.is_superuser:
        erro = "O usuário root/dono não pode ser desativado por esta tela."

    elif acao not in ["ativar", "desativar"]:
        erro = "Ação inválida."

    elif request.method == "POST":
        usuario_alvo.is_active = acao == "ativar"
        usuario_alvo.save()
        return redirect("listar_usuarios")

    contexto = {
        "usuario_alvo": usuario_alvo,
        "acao": acao,
        "erro": erro,
    }

    return render(request, "core/alterar_status_usuario.html", contexto)