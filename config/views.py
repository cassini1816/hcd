"""Páginas gerais e suporte ao modo offline (PWA + sincronização)."""
import json
import uuid as uuidlib

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, HttpResponse, JsonResponse, QueryDict
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from assentamentos.forms import AssentamentoForm
from assentamentos.models import Assentamento
from familias.cadastro import CadastroFamilia
from familias.models import Familia


@login_required
def home(request):
    return render(request, "home.html", {
        "total_assentamentos": Assentamento.objects.count(),
        "total_familias": Familia.objects.count(),
    })


@login_required
def pendencias(request):
    """A lista em si vem do IndexedDB do aparelho (ver static/js/offline.js)."""
    return render(request, "pendencias.html")


def offline(request):
    return render(request, "offline.html")


@never_cache
def service_worker(request):
    # Servido na raiz para que o escopo do service worker seja o site todo.
    response = FileResponse(open(settings.BASE_DIR / "static" / "js" / "sw.js", "rb"),
                            content_type="application/javascript")
    response["Service-Worker-Allowed"] = "/"
    return response


def manifest(request):
    return render(request, "manifest.webmanifest", content_type="application/manifest+json")


def _querydict(dados):
    """Converte o JSON vindo do aparelho em QueryDict, como um POST de formulário.
    Listas viram valores múltiplos (ex.: caixas de seleção de deficiência)."""
    qd = QueryDict(mutable=True)
    for chave, valor in dados.items():
        if isinstance(valor, list):
            qd.setlist(str(chave), [str(v) for v in valor])
        elif valor is not None:
            qd[str(chave)] = str(valor)
    return qd


def _sincronizar_assentamento(item_uuid, dados):
    instancia = Assentamento.objects.filter(uuid=item_uuid).first()
    form = AssentamentoForm(dados, instance=instancia)
    if not form.is_valid():
        return None, {c: [str(m) for m in ms] for c, ms in form.errors.items()}
    obj = form.save(commit=False)
    if instancia is None:
        obj.uuid = item_uuid
    obj.save()
    return reverse("assentamentos:detalhe", args=[obj.pk]), None


def _sincronizar_familia(item_uuid, dados):
    instancia = Familia.objects.filter(uuid=item_uuid).prefetch_related("pessoas").first()
    cadastro = CadastroFamilia(dados, instance=instancia)
    if not cadastro.is_valid():
        return None, cadastro.erros()
    if instancia is None:
        cadastro.familia_form.instance.uuid = item_uuid
    familia = cadastro.save()
    return reverse("familias:detalhe", args=[familia.pk]), None


SYNC_TIPOS = {"assentamento": _sincronizar_assentamento, "familia": _sincronizar_familia}


@require_POST
def sincronizar(request):
    """
    Recebe um cadastro criado ou editado offline (ou online, pelas telas com JavaScript).

    Corpo JSON: {"tipo": "assentamento"|"familia", "uuid": "...", "dados": {campo: valor | [valores]}}
    O uuid torna a operação idempotente: reenviar o mesmo item atualiza o registro
    existente em vez de criar outro. A validação é a mesma das telas.
    """
    if not request.user.is_authenticated:
        return JsonResponse({"ok": False, "erro": "sessao_expirada"}, status=401)
    try:
        corpo = json.loads(request.body)
        item_uuid = uuidlib.UUID(str(corpo["uuid"]))
        sincronizar_tipo = SYNC_TIPOS[corpo["tipo"]]
        if not isinstance(corpo["dados"], dict):
            raise ValueError
        dados = _querydict(corpo["dados"])
    except (ValueError, KeyError, TypeError):
        return JsonResponse({"ok": False, "erro": "requisicao_invalida"}, status=400)

    url, erros = sincronizar_tipo(item_uuid, dados)
    if erros:
        return JsonResponse({"ok": False, "erro": "validacao", "erros": erros}, status=422)
    return JsonResponse({"ok": True, "url": url})


def healthcheck(request):
    return HttpResponse("ok", content_type="text/plain")
