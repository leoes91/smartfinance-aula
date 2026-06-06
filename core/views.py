from django.shortcuts import render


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
            receita = float(request.POST.get("receita"))
            despesa = float(request.POST.get("despesa"))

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
    return render(request, "core/dashboard.html")