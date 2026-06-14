import csv
import io
import json
import re
import unicodedata
import uuid
from calendar import monthrange
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation

from django.contrib.auth import authenticate, login as auth_login, logout as auth_logout
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.models import User
from django.db.models import Count, Max, Min, Q, Sum
from django.http import HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone

from .models import Movimentacao, Categoria
from .services.finance_engine import (
    calcular_resumo_financeiro,
    calcular_saldo_simples,
    classificar_saldo,
    validar_despesa_com_saldo,
)


def usuario_pode_gerenciar_usuarios(user):
    return user.is_authenticated and (user.is_staff or user.is_superuser)


def usuarios_gerenciaveis_por(usuario_logado):
    if usuario_logado.is_superuser:
        return User.objects.all()

    return User.objects.filter(is_superuser=False, is_staff=False)


def categorias_disponiveis(usuario):
    return Categoria.objects.filter(
        Q(usuario=usuario) | Q(usuario__isnull=True)
    )


def categoria_pode_ser_gerenciada(usuario, categoria):
    if categoria.usuario == usuario:
        return True

    if categoria.usuario is None and (usuario.is_staff or usuario.is_superuser):
        return True

    return False


def categorias_gerenciaveis(usuario):
    if usuario.is_staff or usuario.is_superuser:
        return Categoria.objects.filter(
            Q(usuario=usuario) | Q(usuario__isnull=True)
        )

    return Categoria.objects.filter(usuario=usuario)


def obter_categoria_do_usuario(categoria_id, usuario):
    return get_object_or_404(
        categorias_disponiveis(usuario),
        id=categoria_id,
    )


def normalizar_texto(texto):
    texto = str(texto or "").strip().lower()
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    texto = re.sub(r"[^a-z0-9]+", "_", texto)
    return texto.strip("_")


def converter_valor_brasileiro(valor):
    if valor is None:
        raise ValueError("Valor inválido")

    valor = str(valor).strip()

    if not valor:
        raise ValueError("Valor inválido")

    valor = (
        valor.replace("−", "-")
        .replace("–", "-")
        .replace("R$", "")
        .replace("$", "")
        .replace("€", "")
        .replace("£", "")
        .replace(" ", "")
        .replace("\xa0", "")
    )

    negativo = (
        valor.startswith("-")
        or valor.endswith("-")
        or (valor.startswith("(") and valor.endswith(")"))
    )

    valor = valor.replace("-", "")
    valor = valor.replace("(", "").replace(")", "")

    if not valor:
        raise ValueError("Valor inválido")

    ultima_virgula = valor.rfind(",")
    ultimo_ponto = valor.rfind(".")

    if "," in valor and "." in valor:
        if ultima_virgula > ultimo_ponto:
            valor = valor.replace(".", "")
            valor = valor.replace(",", ".")
        else:
            valor = valor.replace(",", "")

    elif "," in valor:
        parte_decimal = valor.split(",")[-1]

        if len(parte_decimal) <= 2:
            valor = valor.replace(",", ".")
        else:
            valor = valor.replace(",", "")

    elif "." in valor:
        parte_decimal = valor.split(".")[-1]

        if len(parte_decimal) <= 2:
            valor = valor
        else:
            valor = valor.replace(".", "")

    try:
        numero = Decimal(valor)
    except InvalidOperation:
        raise ValueError("Valor inválido")

    if negativo:
        numero = numero * Decimal("-1")

    return numero


def converter_data_formulario(valor):
    if not valor:
        return timezone.localdate()

    try:
        return datetime.strptime(valor, "%Y-%m-%d").date()
    except ValueError:
        raise ValueError("Data inválida")


def converter_data_importacao(valor):
    if not valor:
        raise ValueError("Data inválida")

    valor = str(valor).strip()

    formatos = [
        "%d/%m/%Y",
        "%Y-%m-%d",
        "%d-%m-%Y",
        "%d/%m/%y",
        "%m/%d/%Y",
        "%Y/%m/%d",
    ]

    for formato in formatos:
        try:
            return datetime.strptime(valor, formato).date()
        except ValueError:
            pass

    raise ValueError("Data inválida")


def mapa_meses():
    return {
        "jan": 1,
        "janeiro": 1,
        "feb": 2,
        "fev": 2,
        "fevereiro": 2,
        "mar": 3,
        "marco": 3,
        "abr": 4,
        "abril": 4,
        "apr": 4,
        "mai": 5,
        "maio": 5,
        "may": 5,
        "jun": 6,
        "junho": 6,
        "jul": 7,
        "julho": 7,
        "ago": 8,
        "agosto": 8,
        "aug": 8,
        "set": 9,
        "setembro": 9,
        "sep": 9,
        "out": 10,
        "outubro": 10,
        "oct": 10,
        "nov": 11,
        "novembro": 11,
        "dez": 12,
        "dezembro": 12,
        "dec": 12,
    }


def converter_data_pdf(valor, ano_referencia=None):
    valor_original = str(valor or "").strip()
    valor_normalizado = normalizar_texto(valor_original)
    meses = mapa_meses()

    try:
        return converter_data_importacao(valor_original)
    except ValueError:
        pass

    ano = ano_referencia or timezone.localdate().year

    resultado_dd_mm = re.fullmatch(r"(\d{1,2})/(\d{1,2})", valor_original)

    if resultado_dd_mm:
        dia = int(resultado_dd_mm.group(1))
        mes = int(resultado_dd_mm.group(2))

        try:
            return datetime(ano, mes, dia).date()
        except ValueError:
            raise ValueError("Data inválida")

    partes = valor_normalizado.split("_")

    if len(partes) >= 3:
        try:
            dia = int(partes[0])
            mes = meses.get(partes[1])
            ano_texto = int(partes[2])

            if mes:
                return datetime(ano_texto, mes, dia).date()
        except ValueError:
            pass

    if len(partes) >= 2:
        try:
            dia = int(partes[0])
            mes = meses.get(partes[1])

            if mes:
                return datetime(ano, mes, dia).date()
        except ValueError:
            pass

    raise ValueError("Data inválida")


def obter_campo(linha, *nomes):
    for nome in nomes:
        chave = normalizar_texto(nome)

        if chave in linha:
            valor = linha.get(chave)

            if valor not in [None, ""]:
                return valor

    return ""


def obter_primeiro_campo_existente(linha, aliases):
    for alias in aliases:
        valor = obter_campo(linha, alias)

        if valor not in [None, ""]:
            return valor

    return ""


def obter_categoria_importacao(
    tipo,
    categoria_texto,
    categoria_receita_id,
    categoria_despesa_id,
    usuario,
):
    categoria = None

    if categoria_texto:
        categoria = (
            categorias_disponiveis(usuario)
            .filter(
                nome__iexact=str(categoria_texto).strip(),
                tipo=tipo,
            )
            .first()
        )

    if categoria is None and tipo == "receita" and categoria_receita_id:
        categoria = (
            categorias_disponiveis(usuario)
            .filter(
                id=categoria_receita_id,
                tipo="receita",
            )
            .first()
        )

    if categoria is None and tipo == "despesa" and categoria_despesa_id:
        categoria = (
            categorias_disponiveis(usuario)
            .filter(
                id=categoria_despesa_id,
                tipo="despesa",
            )
            .first()
        )

    if categoria is None:
        categoria, _ = Categoria.objects.get_or_create(
            usuario=usuario,
            nome="Importação",
            tipo=tipo,
        )

    return categoria


def detectar_tipo_por_texto(tipo_texto):
    tipo_texto = normalizar_texto(tipo_texto)

    receitas = [
        "receita",
        "entrada",
        "credito",
        "credit",
        "income",
        "deposito",
        "deposit",
        "recebimento",
    ]

    despesas = [
        "despesa",
        "saida",
        "debito",
        "debit",
        "expense",
        "pagamento",
        "compra",
        "purchase",
    ]

    if tipo_texto in receitas:
        return "receita"

    if tipo_texto in despesas:
        return "despesa"

    return None


def detectar_tipo_por_descricao(descricao):
    texto = normalizar_texto(descricao)

    palavras_receita = [
        "pix_recebido",
        "transferencia_recebida",
        "ted_recebida",
        "doc_recebido",
        "deposito",
        "salario",
        "recebimento",
        "credito",
        "estorno",
        "refund",
        "cashback",
    ]

    palavras_despesa = [
        "compra",
        "pix_enviado",
        "transferencia_enviada",
        "debito",
        "boleto",
        "fatura",
        "saque",
        "tarifa",
        "iof",
        "uber",
        "ifood",
        "mercado",
        "supermercado",
        "posto",
        "restaurante",
        "lanchonete",
    ]

    for palavra in palavras_receita:
        if palavra in texto:
            return "receita"

    for palavra in palavras_despesa:
        if palavra in texto:
            return "despesa"

    return None


def montar_lancamento_importado(
    linha,
    tipo_extrato,
    categoria_receita_id,
    categoria_despesa_id,
    usuario,
):
    aliases_data = [
        "data",
        "date",
        "dt",
        "data_lancamento",
        "data_lançamento",
        "data_movimento",
        "data_transacao",
        "data_transação",
        "transaction_date",
        "posted_date",
        "data_compra",
        "data_do_pagamento",
    ]

    aliases_descricao = [
        "descricao",
        "descrição",
        "historico",
        "histórico",
        "lancamento",
        "lançamento",
        "detalhes",
        "estabelecimento",
        "description",
        "memo",
        "payee",
        "narrative",
        "merchant",
        "title",
        "nome",
    ]

    aliases_valor = [
        "valor",
        "valor_r",
        "valor_rs",
        "amount",
        "quantia",
        "value",
        "total",
        "valor_original",
    ]

    aliases_credito = [
        "credito",
        "crédito",
        "credit",
        "entrada",
        "valor_credito",
        "valor_crédito",
        "credit_amount",
        "recebimentos",
    ]

    aliases_debito = [
        "debito",
        "débito",
        "debit",
        "saida",
        "saída",
        "valor_debito",
        "valor_débito",
        "debit_amount",
        "pagamentos",
    ]

    aliases_tipo = [
        "tipo",
        "type",
        "natureza",
        "operacao",
        "operação",
        "transaction_type",
    ]

    aliases_categoria = [
        "categoria",
        "category",
        "classificacao",
        "classificação",
    ]

    data_texto = obter_primeiro_campo_existente(linha, aliases_data)
    descricao = obter_primeiro_campo_existente(linha, aliases_descricao)
    valor_texto = obter_primeiro_campo_existente(linha, aliases_valor)
    credito_texto = obter_primeiro_campo_existente(linha, aliases_credito)
    debito_texto = obter_primeiro_campo_existente(linha, aliases_debito)
    tipo_texto = obter_primeiro_campo_existente(linha, aliases_tipo)
    categoria_texto = obter_primeiro_campo_existente(linha, aliases_categoria)

    data = converter_data_importacao(data_texto)

    if not descricao:
        descricao = "Movimentação importada"

    tipo_detectado = detectar_tipo_por_texto(tipo_texto)

    if tipo_extrato == "cartao_credito":
        tipo_por_descricao = detectar_tipo_por_descricao(descricao)

        if tipo_por_descricao == "receita":
            tipo = "receita"
        else:
            tipo = "despesa"

        if valor_texto:
            valor = abs(converter_valor_brasileiro(valor_texto))
        elif debito_texto:
            valor = abs(converter_valor_brasileiro(debito_texto))
        elif credito_texto:
            valor = abs(converter_valor_brasileiro(credito_texto))
        else:
            raise ValueError("Valor inválido")

    elif credito_texto:
        tipo = "receita"
        valor = abs(converter_valor_brasileiro(credito_texto))

    elif debito_texto:
        tipo = "despesa"
        valor = abs(converter_valor_brasileiro(debito_texto))

    elif valor_texto:
        valor = converter_valor_brasileiro(valor_texto)

        if tipo_detectado:
            tipo = tipo_detectado
            valor = abs(valor)

        elif valor < 0:
            tipo = "despesa"
            valor = abs(valor)

        else:
            tipo_por_descricao = detectar_tipo_por_descricao(descricao)

            if tipo_por_descricao:
                tipo = tipo_por_descricao
            else:
                tipo = "receita"

            valor = abs(valor)

    else:
        raise ValueError("Valor inválido")

    categoria = obter_categoria_importacao(
        tipo=tipo,
        categoria_texto=categoria_texto,
        categoria_receita_id=categoria_receita_id,
        categoria_despesa_id=categoria_despesa_id,
        usuario=usuario,
    )

    duplicado = Movimentacao.objects.filter(
        usuario=usuario,
        data=data,
        descricao=descricao,
        tipo=tipo,
        valor=valor,
    ).exists()

    return {
        "data": data.strftime("%d/%m/%Y"),
        "data_iso": data.isoformat(),
        "descricao": descricao,
        "tipo": tipo,
        "categoria_id": categoria.id,
        "categoria_nome": categoria.nome,
        "valor": str(valor),
        "duplicado": duplicado,
    }


def extrair_texto_pdf(arquivo, senha_pdf=None):
    try:
        import pdfplumber
    except ImportError:
        raise ValueError("Biblioteca pdfplumber não instalada. Execute: pip install pdfplumber")

    conteudo = arquivo.read()
    textos = []

    try:
        with pdfplumber.open(io.BytesIO(conteudo), password=senha_pdf or "") as pdf:
            for pagina in pdf.pages:
                texto = pagina.extract_text() or ""

                if texto:
                    textos.append(texto)

    except Exception:
        if senha_pdf:
            raise ValueError("Não foi possível abrir o PDF. Verifique se a senha informada está correta.")

        raise ValueError("Não foi possível ler o PDF. Se ele estiver protegido, informe a senha.")

    texto_final = "\n".join(textos).strip()

    if not texto_final:
        raise ValueError("O PDF não possui texto extraível. Pode ser um PDF escaneado/imagem.")

    return texto_final


def localizar_data_na_linha(linha):
    padroes = [
        r"\b\d{2}/\d{2}/\d{4}\b",
        r"\b\d{2}/\d{2}/\d{2}\b",
        r"\b\d{1,2}/\d{1,2}\b",
        r"\b\d{4}-\d{2}-\d{2}\b",
        r"\b\d{1,2}\s+(?:jan|janeiro|fev|fevereiro|mar|março|marco|abr|abril|mai|maio|jun|junho|jul|julho|ago|agosto|set|setembro|out|outubro|nov|novembro|dez|dezembro|feb|apr|may|aug|sep|oct|dec)\s+\d{4}\b",
        r"\b\d{1,2}\s+(?:jan|janeiro|fev|fevereiro|mar|março|marco|abr|abril|mai|maio|jun|junho|jul|julho|ago|agosto|set|setembro|out|outubro|nov|novembro|dez|dezembro|feb|apr|may|aug|sep|oct|dec)\b",
    ]

    for padrao in padroes:
        resultado = re.search(padrao, linha, flags=re.IGNORECASE)

        if resultado:
            return resultado.group(0)

    return None


def localizar_valor_na_linha(linha):
    linha = str(linha or "").replace("−", "-").replace("–", "-")

    padrao = (
        r"(?:[-]\s*)?"
        r"(?:R\$\s*)?"
        r"\d{1,3}(?:[.\s]\d{3})*(?:,\d{2}|\.\d{2})"
        r"\)?-?"
        r"|"
        r"(?:[-]\s*)?"
        r"(?:R\$\s*)?"
        r"\d+(?:,\d{2}|\.\d{2})"
        r"\)?-?"
    )

    valores = re.findall(padrao, linha)

    if not valores:
        return None

    return valores[-1]


def extrair_ano_referencia_pdf(texto):
    padroes = [
        r"Vencimento\s+(\d{2}/\d{2}/\d{4})",
        r"Data de vencimento:\s*(\d{1,2}\s+\w+\s+\d{4})",
        r"FATURA\s+(\d{1,2}\s+\w+\s+\d{4})",
        r"EMISSÃO E ENVIO\s+(\d{1,2}\s+\w+\s+\d{4})",
        r"(\d{2}/\d{2}/\d{4})",
        r"(\d{4}-\d{2}-\d{2})",
        r"(\d{1,2}\s+\w+\s+\d{4})",
    ]

    for padrao in padroes:
        resultado = re.search(padrao, texto, flags=re.IGNORECASE)

        if resultado:
            data_texto = resultado.group(1)

            try:
                return converter_data_pdf(data_texto).year
            except ValueError:
                pass

    return timezone.localdate().year


def detectar_tipo_extrato_pdf(texto, tipo_extrato):
    if tipo_extrato != "automatico":
        return tipo_extrato

    texto_normalizado = normalizar_texto(texto)

    sinais_cartao = [
        "fatura",
        "cartao",
        "cartao_de_credito",
        "ourocard",
        "nubank",
        "transacoes_de",
        "lancamentos_nesta_fatura",
    ]

    for sinal in sinais_cartao:
        if sinal in texto_normalizado:
            return "cartao_credito"

    return "conta_corrente"


def linha_indica_inicio_transacoes(linha):
    texto = normalizar_texto(linha)

    indicadores = [
        "lancamentos_nesta_fatura",
        "transacoes_de",
        "transacoes",
    ]

    for indicador in indicadores:
        if indicador in texto:
            return True

    return False


def deve_parar_transacoes_pdf(linha):
    texto = normalizar_texto(linha)

    indicadores = [
        "parcelamentos_proxima_fatura",
        "total_parcelado_para_proxima_fatura",
        "pagamentos_e_financiamentos",
        "conheca_os_beneficios",
        "fale_conosco",
        "central_de_atendimento",
    ]

    for indicador in indicadores:
        if indicador in texto:
            return True

    return False


def deve_ignorar_linha_pdf(linha, tipo_extrato):
    texto = normalizar_texto(linha)

    if not texto:
        return True

    termos_ignorados = [
        "data_descricao_pais_valor",
        "data_descricao_valor",
        "pagina",
        "leonardo_do_espirito",
        "leonardo_e_s_silva",
        "fatura",
        "emissao_e_envio",
        "resumo_da_fatura",
        "resumo_da_fatura_atual",
        "opcoes_de_pagamento",
        "pagamento_minimo",
        "pagamento_total_da_fatura",
        "pagar_o_valor_total",
        "parcele_a_sua_fatura",
        "pagamento_minimo_de",
        "limite",
        "limites_disponiveis",
        "valor_maximo_para_transacoes",
        "iof_de_compras_internacionais",
        "total_de_compras_de_todos_os_cartoes",
        "outros_lancamentos",
        "total_a_pagar_r",
        "subtotal",
        "us_0_00",
    ]

    for termo in termos_ignorados:
        if texto.startswith(termo):
            return True

    if tipo_extrato == "cartao_credito":
        termos_cartao_ignorados = [
            "pgto",
            "pagamento_recebido",
            "pagamentos_creditos",
            "pagamentos_e_financiamentos",
            "pagamento_em",
            "saldo_restante_da_fatura_anterior",
            "fatura_anterior",
        ]

        for termo in termos_cartao_ignorados:
            if termo in texto:
                return True

    return False


def extrair_linhas_transacoes_pdf(texto):
    linhas = [
        linha.strip()
        for linha in texto.splitlines()
        if linha.strip()
    ]

    linhas_transacoes = []
    em_transacoes = False

    for linha in linhas:
        if linha_indica_inicio_transacoes(linha):
            em_transacoes = True
            continue

        if not em_transacoes:
            continue

        if deve_parar_transacoes_pdf(linha):
            break

        linhas_transacoes.append(linha)

    return linhas_transacoes


def combinar_linhas_pdf_multilinha(linhas):
    linhas_combinadas = []
    buffer = []
    primeira_linha_tem_valor = False

    def descarregar_buffer():
        if not buffer:
            return

        linha_combinada = " ".join(buffer).strip()

        if localizar_data_na_linha(linha_combinada) and localizar_valor_na_linha(linha_combinada):
            linhas_combinadas.append(linha_combinada)

    for linha in linhas:
        tem_data = localizar_data_na_linha(linha) is not None
        tem_valor = localizar_valor_na_linha(linha) is not None

        if tem_data:
            descarregar_buffer()
            buffer = [linha]
            primeira_linha_tem_valor = tem_valor
            continue

        if buffer and not primeira_linha_tem_valor:
            buffer.append(linha)

    descarregar_buffer()

    return linhas_combinadas


def limpar_descricao_pdf(descricao):
    descricao = re.sub(r"•+", " ", descricao)
    descricao = re.sub(r"\*{2,}", " ", descricao)
    descricao = re.sub(r"\b\d{4}\b", " ", descricao)
    descricao = re.sub(r"\bBRL\s*[\d.,]+\s*=\s*USD\s*[\d.,]+", " ", descricao, flags=re.IGNORECASE)
    descricao = re.sub(r"\bUSD\s*[\d.,]+", " ", descricao, flags=re.IGNORECASE)
    descricao = re.sub(r"Convers[aã]o:.*", " ", descricao, flags=re.IGNORECASE)
    descricao = re.sub(r"\b(BR|US)\b$", " ", descricao)
    descricao = re.sub(r"\b\d{1,3}\b$", " ", descricao)
    descricao = re.sub(r"\s+", " ", descricao)
    return descricao.strip(" -|:")


def montar_lancamento_pdf(
    linha,
    tipo_extrato,
    categoria_receita_id,
    categoria_despesa_id,
    usuario,
    ano_referencia=None,
):
    data_texto = localizar_data_na_linha(linha)
    valor_texto = localizar_valor_na_linha(linha)

    if not data_texto or not valor_texto:
        raise ValueError("Linha sem data ou valor reconhecido.")

    data = converter_data_pdf(data_texto, ano_referencia=ano_referencia)
    valor_original = converter_valor_brasileiro(valor_texto)

    descricao = linha
    descricao = descricao.replace(data_texto, "")
    descricao = descricao.replace(valor_texto, "")
    descricao = descricao.replace("R$", "")
    descricao = limpar_descricao_pdf(descricao)

    if not descricao:
        descricao = "Movimentação importada do PDF"

    if tipo_extrato == "cartao_credito":
        tipo_por_descricao = detectar_tipo_por_descricao(descricao)

        if tipo_por_descricao == "receita":
            tipo = "receita"
        else:
            tipo = "despesa"

        valor = abs(valor_original)

    else:
        if valor_original < 0:
            tipo = "despesa"
            valor = abs(valor_original)

        else:
            tipo_por_descricao = detectar_tipo_por_descricao(descricao)

            if tipo_por_descricao:
                tipo = tipo_por_descricao
            else:
                tipo = "receita"

            valor = abs(valor_original)

    categoria = obter_categoria_importacao(
        tipo=tipo,
        categoria_texto="",
        categoria_receita_id=categoria_receita_id,
        categoria_despesa_id=categoria_despesa_id,
        usuario=usuario,
    )

    duplicado = Movimentacao.objects.filter(
        usuario=usuario,
        data=data,
        descricao=descricao,
        tipo=tipo,
        valor=valor,
    ).exists()

    return {
        "data": data.strftime("%d/%m/%Y"),
        "data_iso": data.isoformat(),
        "descricao": descricao,
        "tipo": tipo,
        "categoria_id": categoria.id,
        "categoria_nome": categoria.nome,
        "valor": str(valor),
        "duplicado": duplicado,
    }


def gerar_preview_pdf(
    arquivo,
    tipo_extrato,
    categoria_receita_id,
    categoria_despesa_id,
    usuario,
    senha_pdf=None,
):
    texto = extrair_texto_pdf(arquivo, senha_pdf=senha_pdf)
    tipo_extrato = detectar_tipo_extrato_pdf(texto, tipo_extrato)
    ano_referencia = extrair_ano_referencia_pdf(texto)

    preview = []
    erros = []

    linhas_transacoes = extrair_linhas_transacoes_pdf(texto)
    linhas_combinadas = combinar_linhas_pdf_multilinha(linhas_transacoes)

    for linha in linhas_combinadas:
        if deve_ignorar_linha_pdf(linha=linha, tipo_extrato=tipo_extrato):
            continue

        try:
            lancamento = montar_lancamento_pdf(
                linha=linha,
                tipo_extrato=tipo_extrato,
                categoria_receita_id=categoria_receita_id,
                categoria_despesa_id=categoria_despesa_id,
                usuario=usuario,
                ano_referencia=ano_referencia,
            )

            preview.append(lancamento)

        except ValueError:
            continue

    if not preview:
        erros.append(
            "Não foi possível reconhecer lançamentos no PDF. "
            "Verifique se o PDF possui texto selecionável, se a senha está correta "
            "ou se o layout é compatível."
        )

    return preview, erros


def gerar_preview_csv(
    arquivo,
    tipo_extrato,
    categoria_receita_id,
    categoria_despesa_id,
    usuario,
):
    conteudo = arquivo.read()

    try:
        texto = conteudo.decode("utf-8-sig")
    except UnicodeDecodeError:
        texto = conteudo.decode("cp1252")

    amostra = texto[:4096]

    try:
        delimitador = csv.Sniffer().sniff(amostra).delimiter
    except csv.Error:
        delimitador = ";"

    leitor = csv.DictReader(io.StringIO(texto), delimiter=delimitador)

    if not leitor.fieldnames:
        return [], ["Não foi possível identificar o cabeçalho do arquivo."]

    leitor.fieldnames = [
        normalizar_texto(campo)
        for campo in leitor.fieldnames
    ]

    preview = []
    erros = []

    for numero_linha, linha in enumerate(leitor, start=2):
        try:
            lancamento = montar_lancamento_importado(
                linha=linha,
                tipo_extrato=tipo_extrato,
                categoria_receita_id=categoria_receita_id,
                categoria_despesa_id=categoria_despesa_id,
                usuario=usuario,
            )

            preview.append(lancamento)

        except ValueError as erro:
            erros.append(f"Linha {numero_linha}: {erro}")

    return preview, erros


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
    categorias = categorias_disponiveis(request.user).order_by("tipo", "nome")
    data_padrao = timezone.localdate()

    if request.method == "POST":
        try:
            descricao = request.POST.get("descricao")
            categoria_id = request.POST.get("categoria")
            categoria = obter_categoria_do_usuario(categoria_id, request.user)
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
    categorias = categorias_disponiveis(request.user).order_by("tipo", "nome")
    erro = None

    if request.method == "POST":
        try:
            categoria_id = request.POST.get("categoria")
            categoria = obter_categoria_do_usuario(categoria_id, request.user)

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


@login_required(login_url="login")
def listar_categorias(request):
    categorias = categorias_disponiveis(request.user).order_by("usuario", "tipo", "nome")

    contexto = {
        "categorias": categorias,
    }

    return render(request, "core/listar_categorias.html", contexto)


@login_required(login_url="login")
def nova_categoria(request):
    erro = None

    if request.method == "POST":
        nome = request.POST.get("nome")
        tipo = request.POST.get("tipo")

        if not nome:
            erro = "Informe o nome da categoria."

        elif tipo not in ["receita", "despesa"]:
            erro = "Tipo de categoria inválido."

        elif categorias_disponiveis(request.user).filter(
            nome__iexact=nome.strip(),
            tipo=tipo,
        ).exists():
            erro = "Já existe uma categoria com esse nome e tipo disponível para você."

        else:
            Categoria.objects.create(
                usuario=request.user,
                nome=nome.strip(),
                tipo=tipo,
            )

            return redirect("listar_categorias")

    contexto = {
        "erro": erro,
    }

    return render(request, "core/nova_categoria.html", contexto)


@login_required(login_url="login")
def editar_categoria(request, categoria_id):
    categoria = get_object_or_404(
        categorias_gerenciaveis(request.user),
        id=categoria_id,
    )

    erro = None

    if request.method == "POST":
        nome = request.POST.get("nome")
        tipo = request.POST.get("tipo")

        if not nome:
            erro = "Informe o nome da categoria."

        elif tipo not in ["receita", "despesa"]:
            erro = "Tipo de categoria inválido."

        elif categorias_disponiveis(request.user).filter(
            nome__iexact=nome.strip(),
            tipo=tipo,
        ).exclude(id=categoria.id).exists():
            erro = "Já existe outra categoria com esse nome e tipo disponível para você."

        else:
            categoria.nome = nome.strip()
            categoria.tipo = tipo
            categoria.save()

            return redirect("listar_categorias")

    contexto = {
        "categoria": categoria,
        "erro": erro,
    }

    return render(request, "core/editar_categoria.html", contexto)


@login_required(login_url="login")
def excluir_categoria(request, categoria_id):
    categoria = get_object_or_404(
        categorias_gerenciaveis(request.user),
        id=categoria_id,
    )

    if not categoria_pode_ser_gerenciada(request.user, categoria):
        return redirect("listar_categorias")

    movimentacoes_vinculadas = Movimentacao.objects.filter(
        categoria=categoria,
    ).count()

    if request.method == "POST":
        categoria.delete()
        return redirect("listar_categorias")

    contexto = {
        "categoria": categoria,
        "movimentacoes_vinculadas": movimentacoes_vinculadas,
    }

    return render(request, "core/excluir_categoria.html", contexto)


@login_required(login_url="login")
def exportar_movimentacoes_csv(request):
    movimentacoes = (
        Movimentacao.objects
        .filter(usuario=request.user)
        .select_related("categoria")
        .order_by("-data", "-id")
    )

    response = HttpResponse(content_type="text/csv; charset=utf-8-sig")
    response["Content-Disposition"] = 'attachment; filename="smartfinance_movimentacoes.csv"'
    response.write("\ufeff")

    writer = csv.writer(response, delimiter=";")
    writer.writerow(["data", "descricao", "categoria", "tipo", "valor"])

    for item in movimentacoes:
        categoria = item.categoria.nome if item.categoria else ""
        valor = str(item.valor).replace(".", ",")

        writer.writerow([
            item.data.strftime("%d/%m/%Y"),
            item.descricao,
            categoria,
            item.tipo,
            valor,
        ])

    return response


@login_required(login_url="login")
def importar_movimentacoes(request):
    categorias_receita = (
        categorias_disponiveis(request.user)
        .filter(tipo="receita")
        .order_by("nome")
    )
    categorias_despesa = (
        categorias_disponiveis(request.user)
        .filter(tipo="despesa")
        .order_by("nome")
    )
    erros = []

    if request.method == "POST":
        arquivo = request.FILES.get("arquivo")
        tipo_extrato = request.POST.get("tipo_extrato")
        categoria_receita_id = request.POST.get("categoria_receita")
        categoria_despesa_id = request.POST.get("categoria_despesa")
        senha_pdf = request.POST.get("senha_pdf")

        if not arquivo:
            erros.append("Selecione um arquivo CSV ou PDF para importar.")

        else:
            nome_arquivo = arquivo.name.lower()

            try:
                if nome_arquivo.endswith(".csv"):
                    preview, erros_linhas = gerar_preview_csv(
                        arquivo=arquivo,
                        tipo_extrato=tipo_extrato,
                        categoria_receita_id=categoria_receita_id,
                        categoria_despesa_id=categoria_despesa_id,
                        usuario=request.user,
                    )

                elif nome_arquivo.endswith(".pdf"):
                    preview, erros_linhas = gerar_preview_pdf(
                        arquivo=arquivo,
                        tipo_extrato=tipo_extrato,
                        categoria_receita_id=categoria_receita_id,
                        categoria_despesa_id=categoria_despesa_id,
                        usuario=request.user,
                        senha_pdf=senha_pdf,
                    )

                else:
                    preview = []
                    erros_linhas = ["Formato não suportado. Envie um arquivo CSV ou PDF."]

                if preview:
                    request.session["importacao_preview"] = preview
                    request.session["importacao_erros"] = erros_linhas
                    request.session["importacao_metadados"] = {
                        "nome_arquivo": arquivo.name,
                        "tipo_extrato": tipo_extrato,
                    }
                    return redirect("confirmar_importacao")

                erros.extend(erros_linhas)

                if not erros:
                    erros.append("Nenhuma movimentação válida foi encontrada no arquivo.")

            except Exception as erro:
                erros.append(f"Erro ao processar arquivo: {erro}")

    contexto = {
        "categorias_receita": categorias_receita,
        "categorias_despesa": categorias_despesa,
        "erros": erros,
    }

    return render(request, "core/importar_movimentacoes.html", contexto)


@login_required(login_url="login")
def confirmar_importacao(request):
    preview = request.session.get("importacao_preview", [])
    erros = request.session.get("importacao_erros", [])
    metadados = request.session.get("importacao_metadados", {})

    if not preview:
        return redirect("importar_movimentacoes")

    if request.method == "POST":
        acao = request.POST.get("acao")

        if acao == "cancelar":
            request.session.pop("importacao_preview", None)
            request.session.pop("importacao_erros", None)
            request.session.pop("importacao_metadados", None)
            return redirect("importar_movimentacoes")

        importadas = 0
        ignoradas = 0

        lote_importacao = uuid.uuid4().hex
        importado_em = timezone.now()

        nome_arquivo = metadados.get("nome_arquivo", "Arquivo importado")
        tipo_extrato = metadados.get("tipo_extrato", "automatico")
        origem_importacao = f"{tipo_extrato} - {nome_arquivo}"[:150]

        for item in preview:
            data = datetime.strptime(item["data_iso"], "%Y-%m-%d").date()
            valor = Decimal(item["valor"])

            duplicado = Movimentacao.objects.filter(
                usuario=request.user,
                data=data,
                descricao=item["descricao"],
                tipo=item["tipo"],
                valor=valor,
            ).exists()

            if duplicado:
                ignoradas += 1
                continue

            categoria = get_object_or_404(
                categorias_disponiveis(request.user),
                id=item["categoria_id"],
            )

            Movimentacao.objects.create(
                usuario=request.user,
                descricao=item["descricao"],
                tipo=item["tipo"],
                categoria=categoria,
                valor=valor,
                data=data,
                lote_importacao=lote_importacao,
                origem_importacao=origem_importacao,
                importado_em=importado_em,
            )

            importadas += 1

        request.session.pop("importacao_preview", None)
        request.session.pop("importacao_erros", None)
        request.session.pop("importacao_metadados", None)

        categorias_receita = (
            categorias_disponiveis(request.user)
            .filter(tipo="receita")
            .order_by("nome")
        )
        categorias_despesa = (
            categorias_disponiveis(request.user)
            .filter(tipo="despesa")
            .order_by("nome")
        )

        contexto = {
            "categorias_receita": categorias_receita,
            "categorias_despesa": categorias_despesa,
            "resultado": f"{importadas} movimentação(ões) importada(s). {ignoradas} duplicada(s) ignorada(s).",
            "erros": [],
        }

        return render(request, "core/importar_movimentacoes.html", contexto)

    contexto = {
        "preview": preview,
        "erros": erros,
    }

    return render(request, "core/confirmar_importacao.html", contexto)


@login_required(login_url="login")
def listar_importacoes(request):
    importacoes = (
        Movimentacao.objects
        .filter(usuario=request.user)
        .filter(lote_importacao__isnull=False)
        .exclude(lote_importacao="")
        .values("lote_importacao", "origem_importacao")
        .annotate(
            total_movimentacoes=Count("id"),
            valor_total=Sum("valor"),
            primeira_data=Min("data"),
            ultima_data=Max("data"),
            importado_em=Max("importado_em"),
        )
        .order_by("-importado_em")
    )

    contexto = {
        "importacoes": importacoes,
    }

    return render(request, "core/listar_importacoes.html", contexto)


@login_required(login_url="login")
def excluir_importacao(request, lote_importacao):
    movimentacoes = (
        Movimentacao.objects
        .filter(usuario=request.user, lote_importacao=lote_importacao)
        .order_by("data", "id")
    )

    if not movimentacoes.exists():
        return redirect("listar_importacoes")

    resumo = movimentacoes.aggregate(
        total_movimentacoes=Count("id"),
        valor_total=Sum("valor"),
        primeira_data=Min("data"),
        ultima_data=Max("data"),
        importado_em=Max("importado_em"),
    )

    origem_importacao = movimentacoes.first().origem_importacao

    if request.method == "POST":
        movimentacoes.delete()
        return redirect("listar_importacoes")

    contexto = {
        "lote_importacao": lote_importacao,
        "origem_importacao": origem_importacao,
        "resumo": resumo,
        "movimentacoes": movimentacoes,
    }

    return render(request, "core/excluir_importacao.html", contexto)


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
