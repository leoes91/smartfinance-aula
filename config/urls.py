from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("dashboard.urls")),
    path("users/", include("users.urls")),
    path("finance/", include("finance.urls")),
    path("intelligence/", include("intelligence.urls")),
]
