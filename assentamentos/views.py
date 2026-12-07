from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.vary import vary_on_headers

from config.concorrencia import ConflitoDeVersao

from .forms import AssentamentoForm
from .models import Assentamento

POR_PAGINA = 20


@login_required
@vary_on_headers("HX-Request")
def lista(request):
    busca = request.GET.get("q", "").strip()
    qs = Assentamento.objects.annotate(total_familias=Count("familias")).order_by("municipio", "nome")
    if busca:
        qs = qs.filter(Q(nome__icontains=busca) | Q(municipio__icontains=busca))
    pagina = Paginator(qs, POR_PAGINA).get_page(request.GET.get("page"))
    contexto = {"pagina": pagina, "busca": busca}
    if request.headers.get("HX-Request"):
        return render(request, "assentamentos/_resultados.html", contexto)
    return render(request, "assentamentos/lista.html", contexto)


@login_required
def mapa_json(request):
    """Pontos de todos os assentamentos com coordenadas, para o mapa geral."""
    pontos = [
        {
            "uuid": str(a.uuid),
            "nome": a.nome,
            "municipio": a.municipio,
            "lat": float(a.latitude),
            "lng": float(a.longitude),
            "url": reverse("assentamentos:detalhe", args=[a.pk]),
        }
        for a in Assentamento.objects.exclude(latitude=None).exclude(longitude=None)
    ]
    return JsonResponse({"pontos": pontos})


@login_required
def detalhe(request, pk):
    assentamento = get_object_or_404(Assentamento.objects.select_related("criado_por", "atualizado_por"), pk=pk)
    familias = assentamento.familias.prefetch_related("pessoas")
    return render(request, "assentamentos/detalhe.html", {"assentamento": assentamento, "familias": familias})


def _gravar(form, usuario):
    assentamento = form.save(commit=False)
    assentamento.registrar_autoria(usuario)
    assentamento.save()
    return assentamento


@login_required
def novo(request):
    form = AssentamentoForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        assentamento = _gravar(form, request.user)
        messages.success(request, f"Assentamento “{assentamento.nome}” cadastrado.")
        return redirect("assentamentos:detalhe", pk=assentamento.pk)
    return render(request, "assentamentos/form.html", {"form": form, "titulo": "Cadastrar assentamento"})


@login_required
def editar(request, pk):
    assentamento = get_object_or_404(Assentamento, pk=pk)
    form = AssentamentoForm(request.POST or None, instance=assentamento)
    if request.method == "POST" and form.is_valid():
        try:
            _gravar(form, request.user)
        except ConflitoDeVersao as conflito:
            form.add_error(None, conflito.mensagem)
        else:
            messages.success(request, "Assentamento atualizado.")
            return redirect("assentamentos:detalhe", pk=assentamento.pk)
    return render(
        request, "assentamentos/form.html",
        {"form": form, "titulo": "Editar assentamento", "assentamento": assentamento},
    )
