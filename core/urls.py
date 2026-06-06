from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("calcular/", views.calcular_financas, name="calcular_financas"),
    path("movimentacoes/", views.listar_movimentacoes, name="listar_movimentacoes"),
    path("nova-movimentacao/", views.nova_movimentacao, name="nova_movimentacao"),
    path("movimentacoes/<int:movimentacao_id>/editar/", views.editar_movimentacao, name="editar_movimentacao"),
    path("movimentacoes/<int:movimentacao_id>/excluir/", views.excluir_movimentacao, name="excluir_movimentacao"),
]