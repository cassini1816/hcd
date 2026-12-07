"""Controle de concorrência otimista.

Problema: com o modo offline, um técnico pode editar uma cópia antiga de um
cadastro e sincronizar horas depois. Sem controle, essa cópia antiga apagaria
em silêncio as alterações feitas por outra pessoa nesse meio-tempo.

Solução, em duas camadas:
1. Formulário (ControleVersaoMixin): leva num campo oculto a versão do registro
   quando foi aberto; se o registro mudou, recusa com uma mensagem clara.
2. Banco (Versionado.save): a gravação só acontece com
   UPDATE ... WHERE versao = <versão lida>. Isso fecha a janela entre a checagem
   do formulário e a gravação (duas pessoas salvando quase ao mesmo tempo).

A versão é um contador inteiro, incrementado a cada gravação: não depende da
resolução do relógio, como dependia a primeira versão (data_atualizacao).
"""
from django import forms
from django.db import models, transaction
from django.utils import timezone
from django.utils.formats import date_format


def mensagem_conflito(atual):
    autor = getattr(atual, "atualizado_por", None)
    quem = (autor.get_full_name() or autor.username) if autor else "outra pessoa"
    quando = date_format(timezone.localtime(atual.data_atualizacao), "d/m/Y \\à\\s H:i")
    return (
        f"Este cadastro foi alterado por {quem} em {quando}, depois que você o abriu. "
        "Para não apagar essas mudanças, nada foi gravado. Abra o cadastro novamente, "
        "confira os dados atuais e refaça a sua alteração."
    )


class ConflitoDeVersao(Exception):
    """O registro foi gravado por outra pessoa entre a leitura e a gravação."""

    def __init__(self, atual):
        self.atual = atual
        self.mensagem = mensagem_conflito(atual)
        super().__init__(self.mensagem)


class Versionado(models.Model):
    versao = models.PositiveIntegerField("versão", default=1, editable=False)

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if self._state.adding:
            return super().save(*args, **kwargs)
        esperada = self.versao
        with transaction.atomic():
            gerenciador = type(self)._default_manager
            if not gerenciador.filter(pk=self.pk, versao=esperada).update(versao=esperada + 1):
                raise ConflitoDeVersao(gerenciador.select_related("atualizado_por").get(pk=self.pk))
            self.versao = esperada + 1
            super().save(*args, **kwargs)


class ControleVersaoMixin(forms.Form):
    versao = forms.CharField(required=False, widget=forms.HiddenInput)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.initial["versao"] = str(self.instance.versao)

    def clean(self):
        dados = super().clean()
        enviada = dados.get("versao")
        # Sem versão enviada (cadastro novo ou página antiga em cache) não há o que comparar
        # aqui; a camada do banco (Versionado.save) continua protegendo contra gravação simultânea.
        if self.instance.pk and enviada and enviada != str(self.instance.versao):
            raise forms.ValidationError(mensagem_conflito(self.instance), code="conflito")
        return dados
