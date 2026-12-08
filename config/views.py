"""Páginas gerais e suporte ao modo offline (PWA + sincronização)."""
import hashlib
import json
import uuid as uuidlib
from pathlib import Path

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse, QueryDict
from django.shortcuts import render
from django.templatetags.static import static
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from assentamentos import sincronizacao as sincronizacao_assentamento
from assentamentos.models import Assentamento
from familias import sincronizacao as sincronizacao_familia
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


def acessibilidade(request):
    """Página pública exigida pelo eMAG: recursos de acessibilidade e canal para relatar barreiras."""
    return render(request, "acessibilidade.html")


ARQUIVO_SW = settings.BASE_DIR / "static" / "js" / "sw.js"

# Telas guardadas para uso offline logo após o login (nomes de rota, não URLs).
PAGINAS_OFFLINE = [
    "home", "assentamentos:lista", "assentamentos:novo", "assentamentos:mapa_json",
    "familias:lista", "familias:nova", "pendencias", "offline", "acessibilidade",
]
# Rotas que nunca vão para o cache (autenticação, escrita, administração).
NUNCA_GUARDAR = ["admin:index", "login", "logout", "sincronizar", "service_worker"]


def configuracao_service_worker():
    """Gera a configuração do service worker a partir das rotas e dos arquivos reais.

    Antes, as listas eram escritas à mão em sw.js e já tinham ficado desatualizadas
    (faltava static/js/cadastro.js). A versão do cache é um hash do conteúdo: qualquer
    mudança em um arquivo estático ou no próprio sw.js renova o cache nos aparelhos.
    """
    pasta = Path(settings.STATICFILES_DIRS[0])
    arquivos = sorted(p for p in pasta.rglob("*") if p.is_file() and p != ARQUIVO_SW)
    resumo = hashlib.sha256()
    for caminho in [*arquivos, ARQUIVO_SW]:
        resumo.update(caminho.read_bytes())
    return {
        "versao": resumo.hexdigest()[:12],
        "estaticos": [static(p.relative_to(pasta).as_posix()) for p in arquivos] + [reverse("manifest")],
        "paginas": [reverse(nome) for nome in PAGINAS_OFFLINE],
        "nuncaGuardar": [reverse(nome) for nome in NUNCA_GUARDAR],
    }


@never_cache
def service_worker(request):
    # Servido na raiz para que o escopo do service worker seja o site todo.
    conteudo = (
        f"self.COHAPAR = {json.dumps(configuracao_service_worker())};\n"
        + ARQUIVO_SW.read_text(encoding="utf-8")
    )
    response = HttpResponse(conteudo, content_type="application/javascript; charset=utf-8")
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


# Cada app é dono da regra de gravação da sua entidade; aqui só se despacha pelo tipo.
SYNC_TIPOS = {
    "assentamento": sincronizacao_assentamento.sincronizar,
    "familia": sincronizacao_familia.sincronizar,
}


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

    url, erros = sincronizar_tipo(item_uuid, dados, request.user)
    if erros:
        return JsonResponse({"ok": False, "erro": "validacao", "erros": erros}, status=422)
    return JsonResponse({"ok": True, "url": url})
