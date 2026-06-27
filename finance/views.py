from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.http import JsonResponse
from django.shortcuts import redirect, render

from .models import Transaction


@login_required(login_url="/users/login/")
def finance_list(request):
    transactions = Transaction.objects.filter(user=request.user)

    total_income = transactions.filter(type="receita").aggregate(Sum("amount"))["amount__sum"] or Decimal("0.00")
    total_expense = transactions.filter(type="despesa").aggregate(Sum("amount"))["amount__sum"] or Decimal("0.00")
    balance = total_income - total_expense

    context = {
        "transactions": transactions,
        "total_income": total_income,
        "total_expense": total_expense,
        "balance": balance,
    }

    return render(request, "finance_list.html", context)


@login_required(login_url="/users/login/")
def finance_add(request):
    if request.method == "POST":
        Transaction.objects.create(
            user=request.user,
            description=request.POST.get("description"),
            amount=request.POST.get("amount"),
            date=request.POST.get("date"),
            category=request.POST.get("category"),
            type=request.POST.get("type"),
        )

        return redirect("finance:list")

    return render(request, "finance_add.html")


@login_required(login_url="/users/login/")
def finance_summary_api(request):
    transactions = Transaction.objects.filter(user=request.user)

    total_income = transactions.filter(type="receita").aggregate(Sum("amount"))["amount__sum"] or Decimal("0.00")
    total_expense = transactions.filter(type="despesa").aggregate(Sum("amount"))["amount__sum"] or Decimal("0.00")
    balance = total_income - total_expense

    return JsonResponse(
        {
            "total_income": float(total_income),
            "total_expense": float(total_expense),
            "balance": float(balance),
            "transactions_count": transactions.count(),
        }
    )
