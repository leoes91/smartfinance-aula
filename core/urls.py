from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("calcular/", views.calcular_financas, name="calcular_financas"),
    path("dashboard/", views.dashboard, name="dashboard"),
]