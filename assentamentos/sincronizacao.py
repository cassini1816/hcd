"""Gravação de um assentamento recebido da fila offline (ver config.views.sincronizar)."""
from django.urls import reverse

from config.concorrencia import ConflitoDeVersao

from .forms import AssentamentoForm
from .models import Assentamento


def sincronizar(item_uuid, dados, usuario):
    """Cria ou atualiza pelo uuid gerado no aparelho. Retorna (url, None) ou (None, erros)."""
    instancia = Assentamento.objects.filter(uuid=item_uuid).first()
    form = AssentamentoForm(dados, instance=instancia)
    if not form.is_valid():
        return None, {campo: [str(m) for m in msgs] for campo, msgs in form.errors.items()}
    assentamento = form.save(commit=False)
    if instancia is None:
        assentamento.uuid = item_uuid
    assentamento.registrar_autoria(usuario)
    try:
        assentamento.save()
    except ConflitoDeVersao as conflito:
        return None, {"__all__": [conflito.mensagem]}
    return reverse("assentamentos:detalhe", args=[assentamento.pk]), None
