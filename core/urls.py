from django.urls import path
from . import ai_views, report_views, views

urlpatterns = [
    path("", views.home, name="home"),

    path("login/", views.login_usuario, name="login"),
    path("logout/", views.logout_usuario, name="logout"),

    path("dashboard/", views.dashboard, name="dashboard"),
    path("ia/", ai_views.assistente_ia, name="assistente_ia"),
    path("ia/chat/", ai_views.chat_ia, name="chat_ia"),
    path("ia/chat/responder/", ai_views.chat_ia_responder, name="chat_ia_responder"),

    path("relatorios/", report_views.relatorios, name="relatorios"),
    path("relatorios/exportar/", report_views.exportar_relatorio_csv, name="exportar_relatorio_csv"),

    path("calcular/", views.calcular_financas, name="calcular_financas"),

    path("movimentacoes/", views.listar_movimentacoes, name="listar_movimentacoes"),
    path("nova-movimentacao/", views.nova_movimentacao, name="nova_movimentacao"),
    path("movimentacoes/importar/", views.importar_movimentacoes, name="importar_movimentacoes"),
    path("movimentacoes/importar/confirmar/", views.confirmar_importacao, name="confirmar_importacao"),
    path("movimentacoes/importacoes/", views.listar_importacoes, name="listar_importacoes"),
    path("movimentacoes/importacoes/<str:lote_importacao>/excluir/", views.excluir_importacao, name="excluir_importacao"),
    path("movimentacoes/exportar/", views.exportar_movimentacoes_csv, name="exportar_movimentacoes_csv"),
    path("movimentacoes/<int:movimentacao_id>/editar/", views.editar_movimentacao, name="editar_movimentacao"),
    path("movimentacoes/<int:movimentacao_id>/excluir/", views.excluir_movimentacao, name="excluir_movimentacao"),

    path("categorias/", views.listar_categorias, name="listar_categorias"),
    path("categorias/nova/", views.nova_categoria, name="nova_categoria"),
    path("categorias/<int:categoria_id>/editar/", views.editar_categoria, name="editar_categoria"),
    path("categorias/<int:categoria_id>/excluir/", views.excluir_categoria, name="excluir_categoria"),

    path("usuarios/", views.listar_usuarios, name="listar_usuarios"),
    path("usuarios/novo/", views.novo_usuario, name="novo_usuario"),
    path("usuarios/<int:usuario_id>/editar/", views.editar_usuario, name="editar_usuario"),
    path("usuarios/<int:usuario_id>/<str:acao>/", views.alterar_status_usuario, name="alterar_status_usuario"),
]