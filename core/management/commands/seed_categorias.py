from django.core.management.base import BaseCommand
from core.models import Categoria


class Command(BaseCommand):
    help = "Cria categorias iniciais do SmartFinance"

    def handle(self, *args, **kwargs):
        categorias = [
            ("Salário", "receita"),
            ("Freelance", "receita"),
            ("Investimentos", "receita"),
            ("Mercado", "despesa"),
            ("Internet", "despesa"),
            ("Energia", "despesa"),
            ("Água", "despesa"),
            ("Combustível", "despesa"),
            ("Transporte", "despesa"),
            ("Lazer", "despesa"),
            ("Saúde", "despesa"),
            ("Educação", "despesa"),
        ]

        for nome, tipo in categorias:
            categoria, criada = Categoria.objects.get_or_create(
                nome=nome,
                tipo=tipo,
            )

            if criada:
                self.stdout.write(self.style.SUCCESS(f"Categoria criada: {categoria}"))
            else:
                self.stdout.write(self.style.WARNING(f"Categoria já existia: {categoria}"))