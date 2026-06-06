from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone


class Categoria(models.Model):
    TIPO_CHOICES = [
        ("receita", "Receita"),
        ("despesa", "Despesa"),
    ]

    usuario = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="categorias",
        null=True,
        blank=True,
    )
    nome = models.CharField(max_length=100)
    tipo = models.CharField(max_length=10, choices=TIPO_CHOICES)

    def __str__(self):
        origem = self.usuario.username if self.usuario else "Sistema"
        return f"{self.nome} ({self.get_tipo_display()}) - {origem}"


class Movimentacao(models.Model):
    TIPO_CHOICES = [
        ("receita", "Receita"),
        ("despesa", "Despesa"),
    ]

    usuario = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="movimentacoes",
        null=True,
        blank=True,
    )
    descricao = models.CharField(max_length=100)
    tipo = models.CharField(max_length=10, choices=TIPO_CHOICES)
    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="movimentacoes",
    )
    valor = models.DecimalField(max_digits=10, decimal_places=2)
    data = models.DateField(default=timezone.localdate)

    lote_importacao = models.CharField(
        max_length=64,
        null=True,
        blank=True,
        db_index=True,
    )
    origem_importacao = models.CharField(
        max_length=150,
        null=True,
        blank=True,
    )
    importado_em = models.DateTimeField(
        null=True,
        blank=True,
    )

    def __str__(self):
        usuario = self.usuario.username if self.usuario else "Sem usuário"
        return f"{self.descricao} - {self.tipo} - R$ {self.valor} - {usuario}"