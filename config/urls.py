from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from . import views
from .login import LoginComLimite

urlpatterns = [
    path("", views.home, name="home"),
    path("entrar/", LoginComLimite.as_view(), name="login"),
    path("sair/", auth_views.LogoutView.as_view(), name="logout"),
    path("assentamentos/", include("assentamentos.urls")),
    path("familias/", include("familias.urls")),
    path("pendencias/", views.pendencias, name="pendencias"),
    path("offline/", views.offline, name="offline"),
    path("acessibilidade/", views.acessibilidade, name="acessibilidade"),
    path("sincronizar/", views.sincronizar, name="sincronizar"),
    path("sw.js", views.service_worker, name="service_worker"),
    path("manifest.webmanifest", views.manifest, name="manifest"),
    path("admin/", admin.site.urls),
]
