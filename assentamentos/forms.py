from django import forms

from config.acessibilidade import FormAcessivelMixin
from config.concorrencia import ControleVersaoMixin

from .models import Assentamento


class AssentamentoForm(ControleVersaoMixin, FormAcessivelMixin, forms.ModelForm):
    class Meta:
        model = Assentamento
        fields = ["nome", "municipio", "status", "descricao", "latitude", "longitude"]
        widgets = {
            "descricao": forms.Textarea(attrs={"rows": 3}),
            "latitude": forms.NumberInput(attrs={"step": "0.000001", "inputmode": "decimal"}),
            "longitude": forms.NumberInput(attrs={"step": "0.000001", "inputmode": "decimal"}),
        }
        help_texts = {
            "latitude": "Toque no mapa ou use o botão “Usar minha localização”.",
        }

    def clean_nome(self):
        return self.cleaned_data["nome"].strip()

    def clean_municipio(self):
        return self.cleaned_data["municipio"].strip()
