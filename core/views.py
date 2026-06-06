from django.http import HttpResponse


def home(request):
    return HttpResponse("SmartFinance AI - Página inicial")