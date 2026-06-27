from django.contrib.auth.models import User
from django.db import models


class Transaction(models.Model):
    """
    Transação financeira do usuário.

    A estrutura segue a sala de aula:
    - user: dono da transação
    - description: descrição
    - amount: valor
    - date: data
    - category: categoria
    - type: receita ou despesa
    """

    TYPE_CHOICES = [
        ("receita", "Receita"),
        ("despesa", "Despesa"),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    description = models.CharField(max_length=255)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    date = models.DateField()
    category = models.CharField(max_length=100)
    type = models.CharField(
        max_length=10,
        choices=TYPE_CHOICES,
        default="despesa",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "-created_at"]

    def __str__(self):
        return f"{self.description} - R$ {self.amount}"
