from django.contrib import admin

from .models import Assentamento


@admin.register(Assentamento)
class AssentamentoAdmin(admin.ModelAdmin):
    list_display = ("nome", "municipio", "status", "latitude", "longitude", "data_cadastro")
    list_filter = ("status", "municipio")
    search_fields = ("nome", "municipio")
    readonly_fields = ("uuid", "data_cadastro", "criado_por", "atualizado_por", "data_atualizacao")

    def save_model(self, request, obj, form, change):
        obj.registrar_autoria(request.user)
        super().save_model(request, obj, form, change)
