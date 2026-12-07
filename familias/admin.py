from django.contrib import admin

from .models import Familia, Pessoa


class PessoaInline(admin.StackedInline):
    model = Pessoa
    extra = 0
    fields = ("papel", "nome", "nome_social", "cpf", "data_nascimento", "parentesco", "genero", "raca", "renda_total")


@admin.register(Familia)
class FamiliaAdmin(admin.ModelAdmin):
    list_display = ("codigo_familiar", "assentamento", "quantidade_moradores", "renda_familiar", "data_cadastro")
    list_filter = ("assentamento__municipio", "situacao_propriedade", "area_risco")
    search_fields = ("codigo_familiar", "pessoas__nome", "pessoas__cpf")
    autocomplete_fields = ("assentamento",)
    readonly_fields = ("uuid", "quantidade_moradores", "renda_familiar", "data_cadastro", "data_atualizacao",
                       "criado_por", "atualizado_por")

    def save_model(self, request, obj, form, change):
        obj.registrar_autoria(request.user)
        super().save_model(request, obj, form, change)
    inlines = [PessoaInline]

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        form.instance.atualizar_totais()
