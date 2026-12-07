"""Registro de autoria (quem cadastrou / quem alterou por último).

Os cadastros têm dados pessoais e sensíveis; a LGPD (art. 6º, X) pede que o
controlador consiga demonstrar quem tratou os dados. É uma preocupação
transversal, por isso fica aqui e não em um app de domínio.
"""
from django.conf import settings
from django.db import models


class Auditavel(models.Model):
    # PROTECT: um usuário com registros não pode ser apagado, só desativado,
    # para não perder a trilha de autoria.
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, editable=False,
        related_name="+", verbose_name="cadastrado por",
    )
    atualizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, editable=False,
        related_name="+", verbose_name="atualizado por",
    )
    data_atualizacao = models.DateTimeField("última atualização", auto_now=True)

    class Meta:
        abstract = True

    def registrar_autoria(self, usuario):
        if usuario is None or not usuario.is_authenticated:
            return
        if self._state.adding:
            self.criado_por = usuario
        self.atualizado_por = usuario
