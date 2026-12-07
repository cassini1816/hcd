"""Gravação de um cadastro de família recebido da fila offline (ver config.views.sincronizar)."""
from django.urls import reverse

from config.concorrencia import ConflitoDeVersao

from .cadastro import CadastroFamilia
from .models import Familia


def sincronizar(item_uuid, dados, usuario):
    """Cria ou atualiza pelo uuid gerado no aparelho. Retorna (url, None) ou (None, erros)."""
    instancia = Familia.objects.filter(uuid=item_uuid).prefetch_related("pessoas").first()
    cadastro = CadastroFamilia(dados, instance=instancia)
    if not cadastro.is_valid():
        return None, cadastro.erros()
    if instancia is None:
        cadastro.familia_form.instance.uuid = item_uuid
    try:
        familia = cadastro.save(usuario)
    except ConflitoDeVersao as conflito:
        return None, {"__all__": [conflito.mensagem]}
    return reverse("familias:detalhe", args=[familia.pk]), None
