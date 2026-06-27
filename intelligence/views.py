import json
import os
import re
from datetime import datetime, timedelta

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render

from finance.models import Transaction

try:
    from dotenv import load_dotenv
except Exception:
    def load_dotenv():
        return None

try:
    from groq import Groq
except Exception:
    Groq = None

load_dotenv()


@login_required(login_url="/users/login/")
def chat_view(request):
    return render(request, "chat.html")


def _parse_amount(text):
    match = re.search(r"(\d+(?:[.,]\d{1,2})?)", text)

    if not match:
        return None

    return match.group(1).replace(",", ".")


def _guess_category(text):
    text = text.lower()

    categories = {
        "Alimentação": ["ifood", "mercado", "supermercado", "lanche", "almoço", "jantar", "comida", "restaurante"],
        "Transporte": ["uber", "99", "ônibus", "gasolina", "combustível", "transporte"],
        "Lazer": ["cinema", "show", "lazer", "bar", "viagem"],
        "Moradia": ["aluguel", "energia", "água", "internet", "condomínio", "moradia"],
        "Salário": ["salário", "salario", "pagamento", "recebi", "renda"],
    }

    for category, terms in categories.items():
        if any(term in text for term in terms):
            return category

    return "Outros"


def _local_finance_agent(user_message):
    text = user_message.lower()
    amount = _parse_amount(text)

    income_terms = ["recebi", "ganhei", "salário", "salario", "pagamento", "renda", "pix recebido"]
    expense_terms = ["gastei", "paguei", "comprei", "despesa", "mercado", "ifood", "uber", "aluguel"]

    is_income = any(term in text for term in income_terms)
    is_expense = any(term in text for term in expense_terms)

    if amount and (is_income or is_expense):
        transaction_type = "receita" if is_income and not is_expense else "despesa"
        transaction_date = datetime.now().date()

        if "ontem" in text:
            transaction_date = transaction_date - timedelta(days=1)

        description = user_message.strip()[:80]

        return {
            "is_transaction": True,
            "amount": float(amount),
            "date": transaction_date.strftime("%Y-%m-%d"),
            "category": _guess_category(text),
            "type": transaction_type,
            "description": description,
        }

    return {
        "is_transaction": False,
        "reply": (
            "Posso registrar receitas e despesas para você. "
            "Exemplo: 'Gastei 50 no mercado' ou 'Recebi 3000 de salário'."
        ),
    }


@login_required(login_url="/users/login/")
def chat_api(request):
    if request.method != "POST":
        return JsonResponse({"error": "Invalid request"}, status=400)

    user_message = request.POST.get("message", "").strip()

    if not user_message:
        return JsonResponse({"reply": "Digite uma mensagem para eu analisar."})

    today = datetime.now().strftime("%Y-%m-%d")

    system_prompt = f"""
Você é o SmartFinance AI, um assistente financeiro integrado a um painel Django.

Se a mensagem contiver o registro de um gasto ou ganho financeiro, retorne APENAS um JSON válido neste formato:
{{"is_transaction": true, "amount": 100.50, "date": "{today}", "category": "Alimentação", "type": "despesa", "description": "Comida"}}

Regras:
- amount deve ser número.
- date deve estar em YYYY-MM-DD. Hoje é {today}.
- category deve ser uma destas: Alimentação, Transporte, Lazer, Moradia, Salário, Outros.
- type deve ser receita ou despesa.
- Se não for transação, retorne: {{"is_transaction": false, "reply": "sua resposta aqui"}}
"""

    result = None
    groq_key = os.getenv("GROQ_API_KEY")

    if Groq is not None and groq_key:
        try:
            client = Groq(api_key=groq_key)
            response = client.chat.completions.create(
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message},
                ],
                model=os.getenv("GROQ_MODEL", "llama-3.1-8b-instant"),
                response_format={"type": "json_object"},
            )

            result = json.loads(response.choices[0].message.content)
        except Exception:
            result = None

    if result is None:
        result = _local_finance_agent(user_message)

    if result.get("is_transaction"):
        transaction = Transaction.objects.create(
            user=request.user,
            description=result.get("description", "Transação automática"),
            amount=result.get("amount"),
            date=result.get("date", today),
            category=result.get("category", "Outros"),
            type=result.get("type", "despesa"),
        )

        return JsonResponse(
            {
                "reply": (
                    f"Lançamento feito. Registrei uma {transaction.type} "
                    f"de R$ {transaction.amount:.2f} em {transaction.category}."
                )
            }
        )

    return JsonResponse(
        {
            "reply": result.get(
                "reply",
                "Não consegui interpretar como lançamento financeiro.",
            )
        }
    )
