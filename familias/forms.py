from decimal import Decimal

from django import forms
from django.forms import BaseInlineFormSet, inlineformset_factory

from assentamentos.models import Assentamento
from config.acessibilidade import FormAcessivelMixin

from . import opcoes
from .models import Familia, Pessoa
from .validadores import validar_cpf, validar_nascimento, validar_nis, validar_telefone

SIM_NAO = [(False, "Não"), (True, "Sim")]
SIM_NAO_VAZIO = [("", "Não informado"), (True, "Sim"), (False, "Não")]


def numero(**attrs):
    return forms.NumberInput(attrs={"inputmode": "numeric", "min": 0, **attrs})


def dinheiro():
    return forms.NumberInput(attrs={"inputmode": "decimal", "min": 0, "step": "0.01", "placeholder": "0,00"})


# ============================================================ Família
class FamiliaForm(FormAcessivelMixin, forms.ModelForm):
    # Escolhido pelo uuid (e não pelo id) para que uma família criada offline possa
    # apontar para um assentamento também criado offline, ainda sem id no servidor.
    assentamento = forms.ModelChoiceField(
        queryset=Assentamento.objects.all(), to_field_name="uuid", label="Assentamento",
        empty_label="Selecione o assentamento",
        error_messages={"invalid_choice": "Assentamento não encontrado. Sincronize os assentamentos pendentes primeiro."},
    )
    interesse_por = forms.MultipleChoiceField(
        label="Interesse por", choices=opcoes.Interesse.choices, required=False,
        widget=forms.CheckboxSelectMultiple,
    )
    possui_conjuge = forms.TypedChoiceField(
        label="O responsável possui cônjuge ou companheiro(a) que mora junto?",
        choices=SIM_NAO, coerce=lambda v: v in (True, "True"), initial=False,
    )

    class Meta:
        model = Familia
        exclude = ["uuid", "quantidade_moradores", "renda_familiar", "data_cadastro", "data_atualizacao"]
        widgets = {
            "numero": forms.TextInput(attrs={"inputmode": "numeric"}),
            "cep": forms.TextInput(attrs={"inputmode": "numeric", "placeholder": "00000-000"}),
            "tempo_residencia_imovel": numero(),
            "tempo_residencia_municipio": numero(),
            "celular": forms.TextInput(attrs={"type": "tel", "placeholder": "(41) 99999-9999", "autocomplete": "off"}),
            "telefone_fixo": forms.TextInput(attrs={"type": "tel", "autocomplete": "off"}),
            "telefone_recado": forms.TextInput(attrs={"type": "tel", "autocomplete": "off"}),
            "email": forms.EmailInput(attrs={"autocomplete": "off"}),
            "valor_aluguel": dinheiro(),
            "num_quartos": numero(),
            "num_comodos": numero(),
            "rede_esgoto": forms.Select(choices=SIM_NAO),
            "coleta_lixo": forms.Select(choices=SIM_NAO),
            "separacao_reciclaveis": forms.Select(choices=SIM_NAO),
            "banheiro_interno": forms.Select(choices=SIM_NAO_VAZIO),
            "reaproveitamento_materiais": forms.Select(choices=SIM_NAO),
            "recebe_bpc": forms.Select(choices=SIM_NAO),
            "valor_bpc": dinheiro(),
            "recebe_bolsa_familia": forms.Select(choices=SIM_NAO),
            "valor_bolsa_familia": dinheiro(),
            "valor_outro_beneficio": dinheiro(),
            "declaracao_bens": forms.RadioSelect,
        }
        labels = {"autoriza_contato": "Autoriza receber e-mail e SMS da Cohapar"}
        help_texts = {
            "codigo_familiar": "Código de identificação da família definido pela equipe.",
            "area_risco": "Marque se a família reside em área de risco ou insalubre, ou se foi desabrigada.",
        }
        error_messages = {"codigo_familiar": {"unique": "Já existe uma família com este código."}}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields["possui_conjuge"].initial = self.instance.conjuge is not None
            # O campo usa o uuid do assentamento; o valor inicial padrão seria o id.
            self.initial["assentamento"] = self.instance.assentamento.uuid
        self.fields["banheiro_interno"].required = False
        # Sem a opção vazia "---------" que o Django inclui por padrão.
        self.fields["declaracao_bens"].choices = opcoes.DeclaracaoBens.choices

    def clean_codigo_familiar(self):
        codigo = self.cleaned_data["codigo_familiar"].strip().upper()
        if Familia.objects.filter(codigo_familiar=codigo).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Já existe uma família com este código.")
        return codigo

    def clean_celular(self):
        return validar_telefone(self.cleaned_data["celular"], obrigatorio=True)

    def clean_telefone_fixo(self):
        return validar_telefone(self.cleaned_data["telefone_fixo"])

    def clean_telefone_recado(self):
        return validar_telefone(self.cleaned_data["telefone_recado"])

    def clean_cep(self):
        cep = "".join(c for c in self.cleaned_data["cep"] if c.isdigit())
        if cep and len(cep) != 8:
            raise forms.ValidationError("O CEP tem 8 números.")
        return f"{cep[:5]}-{cep[5:]}" if cep else ""

    def clean(self):
        d = super().clean()
        # Campos que só valem em certas condições: exigidos quando aplicáveis, apagados quando não.
        dependentes = [
            ("situacao_propriedade", opcoes.SituacaoPropriedade.ALUGADA, "valor_aluguel", "Informe o valor do aluguel."),
            ("tipo_construcao", opcoes.TipoConstrucao.OUTRO, "tipo_construcao_outro", "Descreva o tipo de construção."),
            ("recebe_bpc", True, "valor_bpc", "Informe o valor do BPC."),
            ("recebe_bolsa_familia", True, "valor_bolsa_familia", "Informe o valor do Bolsa Família."),
        ]
        for campo, valor_ativo, dependente, mensagem in dependentes:
            if campo not in d:
                continue
            if d[campo] == valor_ativo:
                if d.get(dependente) in (None, ""):
                    self.add_error(dependente, mensagem)
            else:
                d[dependente] = None if dependente.startswith("valor") else ""
        if d.get("outro_beneficio") and d.get("valor_outro_beneficio") is None:
            self.add_error("valor_outro_beneficio", "Informe o valor do outro benefício.")
        if not d.get("outro_beneficio"):
            d["valor_outro_beneficio"] = None
        return d


# ============================================================ Pessoas
class PessoaBaseForm(FormAcessivelMixin, forms.ModelForm):
    deficiencias = forms.MultipleChoiceField(
        label="Possui deficiência?", choices=opcoes.Deficiencia.choices, required=True,
        widget=forms.CheckboxSelectMultiple,
        error_messages={"required": "Marque “Não” ou o(s) tipo(s) de deficiência."},
    )
    obrigatorios = ()

    class Meta:
        model = Pessoa
        fields = []
        widgets = {
            "cpf": forms.TextInput(attrs={"inputmode": "numeric", "placeholder": "000.000.000-00", "autocomplete": "off"}),
            "data_nascimento": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "nis": forms.TextInput(attrs={"inputmode": "numeric"}),
            "num_cadunico": forms.TextInput(attrs={"inputmode": "numeric"}),
            "renda_formal": dinheiro(),
            "renda_informal": dinheiro(),
            "renda_total": dinheiro(),
            "tempo_servico_anos": numero(),
        }
        help_texts = {
            "nome_social": "Preencha apenas se a pessoa usa nome social.",
            "renda_formal": "Valor bruto mensal de trabalho com carteira assinada ou registro.",
            "renda_informal": "Valor bruto mensal de trabalho sem registro. Pode ser autodeclarado.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for nome in self.obrigatorios:
            if nome in self.fields:
                self.fields[nome].required = True
        if not self.instance.pk and "deficiencias" in self.fields:
            self.fields["deficiencias"].initial = [opcoes.Deficiencia.NAO]

    def clean_cpf(self):
        cpf = self.cleaned_data.get("cpf", "")
        return validar_cpf(cpf) if cpf else ""

    def clean_nis(self):
        return validar_nis(self.cleaned_data.get("nis", ""))

    def clean_data_nascimento(self):
        return validar_nascimento(self.cleaned_data.get("data_nascimento"))

    def clean_deficiencias(self):
        valores = self.cleaned_data.get("deficiencias", [])
        if opcoes.Deficiencia.NAO in valores and len(valores) > 1:
            raise forms.ValidationError("Marque “Não” ou os tipos de deficiência, não os dois.")
        return valores

    def clean(self):
        d = super().clean()
        if opcoes.Deficiencia.FISICA in (d.get("deficiencias") or []):
            if not d.get("deficiencia_fisica_detalhe"):
                self.add_error("deficiencia_fisica_detalhe", "Especifique a deficiência física.")
        else:
            d["deficiencia_fisica_detalhe"] = ""
        if "renda_formal" in self.fields:
            d["renda_total"] = (d.get("renda_formal") or Decimal("0")) + (d.get("renda_informal") or Decimal("0"))
        return d

    def save(self, commit=True):
        pessoa = super().save(commit=False)
        if "renda_total" in self.cleaned_data:
            pessoa.renda_total = self.cleaned_data["renda_total"] or Decimal("0")
        if commit:
            pessoa.save()
        return pessoa


CAMPOS_TITULAR = [
    "cpf", "rg", "nacionalidade", "nome", "nome_social", "nome_mae", "nome_pai", "genero", "data_nascimento",
    "raca", "deficiencias", "deficiencia_fisica_detalhe", "num_cadunico", "nis", "escolaridade", "estado_civil",
    "profissao", "renda_formal", "situacao_renda_formal", "renda_informal", "situacao_renda_informal",
    "ramo_atividade", "empregador", "tempo_servico_anos",
]


class ResponsavelForm(PessoaBaseForm):
    prefix = "resp"
    obrigatorios = ("cpf", "nome", "nome_mae", "genero", "data_nascimento", "raca", "escolaridade", "estado_civil")

    class Meta(PessoaBaseForm.Meta):
        fields = CAMPOS_TITULAR[:16] + ["situacao_conjugal"] + CAMPOS_TITULAR[16:]
        labels = {"nome": "Nome completo do responsável familiar (sem abreviações)"}

    def __init__(self, *args, familia=None, **kwargs):
        self.familia = familia
        super().__init__(*args, **kwargs)

    def clean_cpf(self):
        cpf = super().clean_cpf()
        outros = Pessoa.objects.filter(papel=Pessoa.Papel.RESPONSAVEL, cpf=cpf)
        if self.familia is not None and self.familia.pk:
            outros = outros.exclude(familia=self.familia)
        if cpf and outros.exists():
            raise forms.ValidationError("Este CPF já é responsável por outra família cadastrada.")
        return cpf


class ConjugeForm(PessoaBaseForm):
    prefix = "conj"
    obrigatorios = ("cpf", "nome", "nome_mae", "genero", "data_nascimento", "raca", "escolaridade")

    class Meta(PessoaBaseForm.Meta):
        fields = CAMPOS_TITULAR
        labels = {"nome": "Nome completo do cônjuge (sem abreviações)"}


class ComponenteForm(PessoaBaseForm):
    obrigatorios = ("nome", "data_nascimento", "parentesco", "genero", "raca")

    class Meta(PessoaBaseForm.Meta):
        fields = [
            "nome", "nome_social", "cpf", "data_nascimento", "parentesco", "escolaridade", "genero", "raca",
            "profissao", "renda_total", "deficiencias", "deficiencia_fisica_detalhe",
        ]
        labels = {"renda_total": "Renda mensal (R$)"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["deficiencias"].required = False
        self.fields["renda_total"].required = False
        self.fields["escolaridade"].initial = opcoes.Escolaridade.SEM


class ComponenteFormSetBase(BaseInlineFormSet):
    def get_queryset(self):
        return super().get_queryset().filter(papel=Pessoa.Papel.COMPONENTE)


ComponenteFormSet = inlineformset_factory(
    Familia, Pessoa, form=ComponenteForm, formset=ComponenteFormSetBase,
    extra=0, can_delete=True, max_num=30, validate_max=True,
)
