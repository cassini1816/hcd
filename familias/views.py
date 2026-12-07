from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.vary import vary_on_headers

from assentamentos.models import Assentamento
from config.concorrencia import ConflitoDeVersao

from .cadastro import CadastroFamilia
from .models import Familia, Pessoa

POR_PAGINA = 20


@login_required
@vary_on_headers("HX-Request")
def lista(request):
    busca = request.GET.get("q", "").strip()
    assentamento_id = request.GET.get("assentamento", "")
    qs = Familia.objects.select_related("assentamento").prefetch_related("pessoas")
    if busca:
        digitos = "".join(c for c in busca if c.isdigit())
        filtro = Q(codigo_familiar__icontains=busca) | Q(
            pessoas__papel=Pessoa.Papel.RESPONSAVEL, pessoas__nome__icontains=busca)
        if len(digitos) == 11:
            filtro |= Q(pessoas__cpf=digitos)
        qs = qs.filter(filtro).distinct()
    if assentamento_id.isdigit():
        qs = qs.filter(assentamento_id=int(assentamento_id))
    pagina = Paginator(qs, POR_PAGINA).get_page(request.GET.get("page"))
    contexto = {
        "pagina": pagina,
        "busca": busca,
        "assentamento_id": assentamento_id,
        "assentamentos": Assentamento.objects.only("id", "nome", "municipio"),
    }
    if request.headers.get("HX-Request"):
        return render(request, "familias/_resultados.html", contexto)
    return render(request, "familias/lista.html", contexto)


@login_required
def detalhe(request, pk):
    familia = get_object_or_404(
        Familia.objects.select_related("assentamento", "criado_por", "atualizado_por").prefetch_related("pessoas"), pk=pk)
    return render(request, "familias/detalhe.html", {"familia": familia})


def _formulario(request, cadastro, titulo, familia=None):
    return render(request, "familias/form.html", {
        "cadastro": cadastro,
        "form": cadastro.familia_form,
        "resp": cadastro.responsavel_form,
        "conj": cadastro.conjuge_form,
        "componentes": cadastro.componentes,
        "erros_gerais": cadastro.erros().get("__all__", []) if request.method == "POST" else [],
        "titulo": titulo,
        "familia": familia,
    })


@login_required
def nova(request):
    inicial = {}
    # Atalho "cadastrar família neste assentamento" vindo da tela de detalhe.
    if uuid := request.GET.get("assentamento"):
        inicial["assentamento"] = Assentamento.objects.filter(uuid=uuid).first()
    cadastro = CadastroFamilia(request.POST or None, initial=inicial)
    if request.method == "POST" and cadastro.is_valid():
        familia = cadastro.save(request.user)
        messages.success(request, f"Família {familia.codigo_familiar} cadastrada.")
        return redirect("familias:detalhe", pk=familia.pk)
    return _formulario(request, cadastro, "Cadastrar família")


@login_required
def editar(request, pk):
    familia = get_object_or_404(Familia.objects.prefetch_related("pessoas"), pk=pk)
    cadastro = CadastroFamilia(request.POST or None, instance=familia)
    if request.method == "POST" and cadastro.is_valid():
        try:
            cadastro.save(request.user)
        except ConflitoDeVersao as conflito:
            cadastro.erros_gerais.append(conflito.mensagem)
        else:
            messages.success(request, "Cadastro da família atualizado.")
            return redirect("familias:detalhe", pk=familia.pk)
    return _formulario(request, cadastro, f"Editar família {familia.codigo_familiar}", familia)
