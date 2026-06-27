import json
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.http import JsonResponse
from django.shortcuts import render

from finance.models import Transaction


@login_required(login_url="/users/login/")
def home(request):
    transactions = Transaction.objects.filter(user=request.user)

    total_income = transactions.filter(type="receita").aggregate(Sum("amount"))["amount__sum"] or Decimal("0.00")
    total_expense = transactions.filter(type="despesa").aggregate(Sum("amount"))["amount__sum"] or Decimal("0.00")
    current_balance = total_income - total_expense

    recent_transactions = transactions[:5]

    ordered_transactions = list(transactions.order_by("date", "created_at"))
    running_balance = Decimal("0.00")
    cashflow_labels = []
    cashflow_values = []

    for transaction in ordered_transactions:
        if transaction.type == "receita":
            running_balance += transaction.amount
        else:
            running_balance -= transaction.amount

        cashflow_labels.append(transaction.date.strftime("%d/%m"))
        cashflow_values.append(float(running_balance))

    if not cashflow_labels:
        cashflow_labels = ["Sem dados"]
        cashflow_values = [0]

    expense_categories = (
        transactions
        .filter(type="despesa")
        .values("category")
        .annotate(total=Sum("amount"))
        .order_by("-total")
    )

    category_labels = [item["category"] for item in expense_categories] or ["Sem despesas"]
    category_values = [float(item["total"]) for item in expense_categories] or [0]

    context = {
        "total_income": total_income,
        "total_expense": total_expense,
        "current_balance": current_balance,
        "recent_transactions": recent_transactions,
        "cashflow_labels": json.dumps(cashflow_labels),
        "cashflow_values": json.dumps(cashflow_values),
        "category_labels": json.dumps(category_labels),
        "category_values": json.dumps(category_values),
    }

    return render(request, "dashboard.html", context)


@login_required(login_url="/users/login/")
def insight_api(request):
    transactions = Transaction.objects.filter(user=request.user)

    if not transactions.exists():
        return JsonResponse(
            {
                "insight": "Registre suas primeiras transações para liberar os insights financeiros."
            }
        )

    total_income = sum(t.amount for t in transactions if t.type == "receita")
    total_expense = sum(t.amount for t in transactions if t.type == "despesa")

    if total_income <= 0 and total_expense > 0:
        insight = "Atenção: existem despesas cadastradas, mas nenhuma receita no período."
    elif total_expense > total_income:
        insight = "Atenção: suas despesas ultrapassaram suas receitas."
    elif total_income > 0:
        percent = (total_expense / total_income) * 100

        if percent >= 80:
            insight = f"Você já comprometeu {percent:.1f}% das suas receitas. Vale revisar os gastos."
        elif percent >= 50:
            insight = f"Você usou {percent:.1f}% das receitas. O cenário está controlado, mas merece acompanhamento."
        else:
            insight = f"Bom controle: suas despesas representam {percent:.1f}% das receitas."
    else:
        insight = "Sem despesas registradas. Continue acompanhando sua movimentação."

    return JsonResponse({"insight": insight})
