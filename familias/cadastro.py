"""
Cadastro completo de uma família: Família + responsável + cônjuge (opcional) +
componentes. Reúne os formulários, valida tudo junto e grava numa única transação,
para que nunca fique uma família sem responsável ou pela metade.

Usado tanto pelas telas (POST normal) quanto pela sincronização offline
(config.views.sincronizar), garantindo as mesmas regras nos dois caminhos.
"""
from django.db import transaction

from .forms import ComponenteFormSet, ConjugeForm, FamiliaForm, ResponsavelForm
from .models import Familia, Pessoa


class CadastroFamilia:
    def __init__(self, data=None, instance=None, initial=None):
        self.instance = instance
        self.familia_form = FamiliaForm(data, instance=instance, initial=initial)
        responsavel = instance.responsavel if instance else None
        conjuge = instance.conjuge if instance else None
        self.responsavel_form = ResponsavelForm(data, instance=responsavel, familia=instance)
        self.conjuge_form = ConjugeForm(data, instance=conjuge)
        self.componentes = ComponenteFormSet(data, instance=instance or Familia(), prefix="comp")
        self.erros_gerais = []  # erros que envolvem mais de um formulário (ex.: CPF repetido)

    @property
    def tem_conjuge(self):
        form = self.familia_form
        if form.is_bound:
            return form.fields["possui_conjuge"].coerce(form.data.get("possui_conjuge"))
        return self.instance is not None and self.instance.conjuge is not None

    def is_valid(self):
        validos = [self.familia_form.is_valid(), self.responsavel_form.is_valid(), self.componentes.is_valid()]
        if self.tem_conjuge:
            validos.append(self.conjuge_form.is_valid())
        self.erros_gerais = self._cpfs_repetidos() if all(validos) else []
        return all(validos) and not self.erros_gerais

    def _cpfs_repetidos(self):
        """Valida entre formulários: a mesma pessoa não pode aparecer duas vezes na família."""
        cpfs = [self.responsavel_form.cleaned_data.get("cpf")]
        if self.tem_conjuge:
            cpfs.append(self.conjuge_form.cleaned_data.get("cpf"))
        cpfs += [f.cleaned_data.get("cpf") for f in self.componentes.forms
                 if f.cleaned_data and not f.cleaned_data.get("DELETE")]
        cpfs = [c for c in cpfs if c]
        if len(cpfs) != len(set(cpfs)):
            return ["O mesmo CPF foi informado para mais de uma pessoa desta família."]
        return []

    @transaction.atomic
    def save(self, usuario=None):
        familia = self.familia_form.save(commit=False)
        familia.registrar_autoria(usuario)
        familia.save()

        responsavel = self.responsavel_form.save(commit=False)
        responsavel.familia, responsavel.papel = familia, Pessoa.Papel.RESPONSAVEL
        responsavel.save()

        if self.tem_conjuge:
            conjuge = self.conjuge_form.save(commit=False)
            conjuge.familia, conjuge.papel = familia, Pessoa.Papel.CONJUGE
            conjuge.save()
        else:
            familia.pessoas.filter(papel=Pessoa.Papel.CONJUGE).delete()

        self.componentes.instance = familia
        for componente in self.componentes.save(commit=False):
            componente.papel = Pessoa.Papel.COMPONENTE
            componente.save()
        for removido in self.componentes.deleted_objects:
            removido.delete()

        familia.atualizar_totais()
        return familia

    def erros(self):
        """Erros num dicionário {nome do campo no HTML: [mensagens]}, para a resposta JSON."""
        erros = {}
        forms = [self.familia_form, self.responsavel_form, *self.componentes.forms]
        if self.tem_conjuge:
            forms.append(self.conjuge_form)
        for form in forms:
            for campo, msgs in form.errors.items():
                chave = "__all__" if campo == "__all__" else form.add_prefix(campo)
                erros.setdefault(chave, []).extend(str(m) for m in msgs)
        gerais = [str(m) for m in self.componentes.non_form_errors()] + self.erros_gerais
        if gerais:
            erros.setdefault("__all__", []).extend(gerais)
        return erros
