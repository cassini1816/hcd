"""Controle de concorrência otimista para os formulários de edição.

Problema: com o modo offline, um técnico pode editar uma cópia antiga de um
cadastro e sincronizar horas depois. Sem controle, essa cópia antiga apagaria
em silêncio as alterações feitas por outra pessoa nesse meio-tempo.

Solução: o formulário leva, num campo oculto, a versão (data_atualizacao) do
registro no momento em que foi aberto. Ao salvar, se o registro mudou desde
então, a gravação é recusada com uma mensagem que diz quem alterou e quando.
O item offline fica em Pendências para a pessoa revisar.
"""
from django import forms
from django.utils import timezone
from django.utils.formats import date_format


class ControleVersaoMixin(forms.Form):
    versao = forms.CharField(required=False, widget=forms.HiddenInput)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.initial["versao"] = self.versao_atual()

    def versao_atual(self):
        return self.instance.data_atualizacao.isoformat()

    def clean(self):
        dados = super().clean()
        enviada = dados.get("versao")
        # Sem versão enviada (cadastro novo ou cliente antigo) não há o que comparar.
        if self.instance.pk and enviada and enviada != self.versao_atual():
            autor = self.instance.atualizado_por
            quem = (autor.get_full_name() or autor.username) if autor else "outra pessoa"
            quando = date_format(timezone.localtime(self.instance.data_atualizacao), "d/m/Y \à\s H:i")
            raise forms.ValidationError(
                f"Este cadastro foi alterado por {quem} em {quando}, depois que você o abriu. "
                "Para não apagar essas mudanças, nada foi gravado. Abra o cadastro novamente, "
                "confira os dados atuais e refaça a sua alteração.",
                code="conflito",
            )
        return dados
