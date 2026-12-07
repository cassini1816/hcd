"""
Família (unidade familiar) e Pessoa (responsável, cônjuge e demais componentes).

Os campos seguem o "Cadastro de Pretendentes" da Cohapar, em quatro etapas:
1. Informações do responsável familiar  → Pessoa(papel=RESPONSAVEL) + endereço/contato na Família
2. Informações do cônjuge               → Pessoa(papel=CONJUGE), opcional
3. Composição familiar                  → Pessoa(papel=COMPONENTE), 0..N
4. Condições de moradia                 → campos de moradia e benefícios na Família

Ficaram de fora, por serem próprios do portal de autoatendimento: senha, captcha,
confirmação de e-mail e escolha de empreendimento. A cidade vem do assentamento.
"""
import uuid
from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models

from assentamentos.models import Assentamento
from config.auditoria import Auditavel
from config.concorrencia import Versionado

from . import opcoes

DINHEIRO = {"max_digits": 10, "decimal_places": 2, "validators": [MinValueValidator(0)]}


class Familia(Auditavel, Versionado):
    uuid = models.UUIDField("identificador de sincronização", default=uuid.uuid4, unique=True, editable=False)
    # PROTECT: não é possível apagar um assentamento com famílias (vínculo territorial, seção 6.1).
    assentamento = models.ForeignKey(
        Assentamento, on_delete=models.PROTECT, related_name="familias", verbose_name="assentamento",
    )
    codigo_familiar = models.CharField("código familiar", max_length=30, unique=True)
    interesse_por = models.JSONField("interesse por", default=list, blank=True)

    # Endereço e contato (etapa 1 da Cohapar)
    endereco = models.CharField("endereço", max_length=200)
    numero = models.CharField("número", max_length=20, help_text="Use “S/N” se não houver número.")
    complemento = models.CharField("complemento", max_length=100, blank=True)
    cep = models.CharField("CEP", max_length=9, blank=True)
    bairro = models.CharField("bairro ou vila", max_length=100)
    tempo_residencia_imovel = models.PositiveSmallIntegerField("tempo de residência no imóvel atual (anos)")
    tempo_residencia_municipio = models.PositiveSmallIntegerField("tempo de residência no município (anos)")
    celular = models.CharField("celular com DDD", max_length=20)
    telefone_fixo = models.CharField("telefone fixo com DDD", max_length=20, blank=True)
    telefone_recado = models.CharField("telefone para recado com DDD", max_length=20, blank=True)
    falar_com = models.CharField("falar com (recado)", max_length=100, blank=True)
    email = models.EmailField("e-mail", blank=True)
    autoriza_contato = models.BooleanField("autoriza receber e-mail e SMS da Cohapar", default=False)

    # Condições de moradia (etapa 4 da Cohapar)
    procedencia = models.CharField("procedência", max_length=10, choices=opcoes.Procedencia.choices,
                                   default=opcoes.Procedencia.URBANA)
    situacao_propriedade = models.CharField("situação da propriedade", max_length=20,
                                            choices=opcoes.SituacaoPropriedade.choices, blank=True)
    valor_aluguel = models.DecimalField("valor do aluguel (R$)", null=True, blank=True, **DINHEIRO)
    num_quartos = models.PositiveSmallIntegerField("nº de quartos", null=True, blank=True)
    num_comodos = models.PositiveSmallIntegerField("nº de cômodos", null=True, blank=True)
    tipo_construcao = models.CharField("tipo de construção", max_length=20,
                                       choices=opcoes.TipoConstrucao.choices, blank=True)
    tipo_construcao_outro = models.CharField("outro tipo de construção", max_length=100, blank=True)
    fonte_energia = models.CharField("fonte de energia", max_length=20,
                                     choices=opcoes.FonteEnergia.choices, blank=True)
    abastecimento_agua = models.CharField("abastecimento de água", max_length=20,
                                          choices=opcoes.AbastecimentoAgua.choices, blank=True)
    rede_esgoto = models.BooleanField("rede de esgoto", default=False)
    coleta_lixo = models.BooleanField("coleta de lixo", default=False)
    separacao_reciclaveis = models.BooleanField("separação de recicláveis", default=False)
    banheiro_interno = models.BooleanField("possui banheiro interno em casa", null=True, blank=True)
    reaproveitamento_materiais = models.BooleanField("houve reaproveitamento de materiais", default=False)
    conservacao = models.CharField("conservação da casa", max_length=10,
                                   choices=opcoes.Conservacao.choices, blank=True)

    # Benefícios de transferência de renda
    recebe_bpc = models.BooleanField("recebe BPC", default=False)
    valor_bpc = models.DecimalField("valor do BPC (R$)", null=True, blank=True, **DINHEIRO)
    recebe_bolsa_familia = models.BooleanField("recebe Bolsa Família", default=False)
    valor_bolsa_familia = models.DecimalField("valor do Bolsa Família (R$)", null=True, blank=True, **DINHEIRO)
    outro_beneficio = models.CharField("outro benefício", max_length=100, blank=True)
    valor_outro_beneficio = models.DecimalField("valor do outro benefício (R$)", null=True, blank=True, **DINHEIRO)
    area_risco = models.BooleanField("reside em área de risco ou insalubre, ou foi desabrigado", default=False)
    declaracao_bens = models.CharField("declaração de bens de moradia", max_length=20,
                                       choices=opcoes.DeclaracaoBens.choices)

    # Calculados a partir das pessoas cadastradas (ver atualizar_totais)
    quantidade_moradores = models.PositiveSmallIntegerField(
        "quantidade de moradores", default=1, validators=[MinValueValidator(1)], editable=False,
    )
    renda_familiar = models.DecimalField(
        "renda familiar (titular e cônjuge)", default=Decimal("0"), editable=False, **DINHEIRO,
    )
    data_cadastro = models.DateTimeField("data de cadastro", auto_now_add=True)

    class Meta:
        ordering = ["codigo_familiar"]
        verbose_name = "família"
        verbose_name_plural = "famílias"
        constraints = [
            models.CheckConstraint(condition=models.Q(quantidade_moradores__gte=1),
                                   name="familia_moradores_positivo"),
        ]

    def __str__(self):
        return self.codigo_familiar

    def save(self, *args, **kwargs):
        self.codigo_familiar = self.codigo_familiar.strip().upper()
        super().save(*args, **kwargs)

    @property
    def responsavel(self):
        return next((p for p in self.pessoas.all() if p.papel == Pessoa.Papel.RESPONSAVEL), None)

    @property
    def conjuge(self):
        return next((p for p in self.pessoas.all() if p.papel == Pessoa.Papel.CONJUGE), None)

    @property
    def componentes(self):
        return [p for p in self.pessoas.all() if p.papel == Pessoa.Papel.COMPONENTE]

    def get_interesse_display(self):
        rotulos = dict(opcoes.Interesse.choices)
        return ", ".join(rotulos.get(i, i) for i in self.interesse_por) or "Não informado"

    def atualizar_totais(self):
        """Moradores = todas as pessoas; renda familiar = titular + cônjuge (como na Cohapar)."""
        # Consulta direta (e não self.pessoas.all()) para não usar um prefetch desatualizado.
        pessoas = list(Pessoa.objects.filter(familia=self))
        self.quantidade_moradores = max(len(pessoas), 1)
        self.renda_familiar = sum(
            (p.renda_total for p in pessoas if p.papel != Pessoa.Papel.COMPONENTE), Decimal("0"),
        )
        Familia.objects.filter(pk=self.pk).update(
            quantidade_moradores=self.quantidade_moradores, renda_familiar=self.renda_familiar,
        )


class Pessoa(models.Model):
    class Papel(models.TextChoices):
        RESPONSAVEL = "responsavel", "Responsável familiar"
        CONJUGE = "conjuge", "Cônjuge"
        COMPONENTE = "componente", "Componente familiar"

    familia = models.ForeignKey(Familia, on_delete=models.CASCADE, related_name="pessoas")
    papel = models.CharField("papel na família", max_length=12, choices=Papel.choices)

    # Identificação
    nome = models.CharField("nome completo (sem abreviações)", max_length=150)
    nome_social = models.CharField("nome social", max_length=150, blank=True)
    cpf = models.CharField("CPF", max_length=11, blank=True, help_text="Somente números.")
    rg = models.CharField("RG", max_length=20, blank=True)
    nacionalidade = models.CharField("nacionalidade", max_length=60, default="Brasil", blank=True)
    nome_mae = models.CharField("nome completo da mãe", max_length=150, blank=True)
    nome_pai = models.CharField("nome completo do pai", max_length=150, blank=True)
    genero = models.CharField("gênero", max_length=15, choices=opcoes.Genero.choices)
    data_nascimento = models.DateField("data de nascimento")
    raca = models.CharField("raça/cor", max_length=15, choices=opcoes.Raca.choices)
    parentesco = models.CharField("parentesco com o responsável", max_length=15,
                                  choices=opcoes.Parentesco.choices, blank=True)
    deficiencias = models.JSONField("possui deficiência?", default=list, blank=True)
    deficiencia_fisica_detalhe = models.CharField("especificar a deficiência física", max_length=150, blank=True)
    num_cadunico = models.CharField("nº CadÚnico", max_length=20, blank=True)
    nis = models.CharField("NIS", max_length=11, blank=True)
    escolaridade = models.CharField("escolaridade", max_length=10, choices=opcoes.Escolaridade.choices, blank=True)
    estado_civil = models.CharField("estado civil", max_length=12, choices=opcoes.EstadoCivil.choices, blank=True)
    situacao_conjugal = models.CharField("situação conjugal", max_length=16,
                                         choices=opcoes.SituacaoConjugal.choices, blank=True)

    # Trabalho e renda
    profissao = models.CharField("profissão", max_length=100, blank=True)
    renda_formal = models.DecimalField("renda bruta formal/registrada (R$)", null=True, blank=True, **DINHEIRO)
    situacao_renda_formal = models.CharField("situação da renda formal", max_length=15,
                                             choices=opcoes.SituacaoRenda.choices, blank=True)
    renda_informal = models.DecimalField("renda bruta informal/por conta própria (R$)", null=True, blank=True,
                                         **DINHEIRO)
    situacao_renda_informal = models.CharField("situação da renda informal", max_length=15,
                                               choices=opcoes.SituacaoRenda.choices, blank=True)
    renda_total = models.DecimalField("renda total (R$)", default=Decimal("0"), **DINHEIRO)
    ramo_atividade = models.CharField("ramo de atividade", max_length=15,
                                      choices=opcoes.RamoAtividade.choices, blank=True)
    empregador = models.CharField("empregador", max_length=150, blank=True)
    tempo_servico_anos = models.PositiveSmallIntegerField("tempo de serviço no emprego atual (anos)",
                                                          null=True, blank=True)

    class Meta:
        ordering = ["familia", "papel", "id"]
        verbose_name = "pessoa"
        verbose_name_plural = "pessoas"
        constraints = [
            # Uma família tem exatamente um responsável e no máximo um cônjuge.
            models.UniqueConstraint(
                fields=["familia", "papel"], condition=models.Q(papel__in=["responsavel", "conjuge"]),
                name="pessoa_papel_unico_por_familia",
            ),
            # O mesmo CPF não pode ser responsável por duas famílias.
            models.UniqueConstraint(
                fields=["cpf"], condition=models.Q(papel="responsavel"), name="pessoa_cpf_responsavel_unico",
            ),
        ]

    def __str__(self):
        return self.nome_social or self.nome

    @property
    def nome_exibicao(self):
        return f"{self.nome_social} ({self.nome})" if self.nome_social else self.nome

    @property
    def cpf_formatado(self):
        c = self.cpf
        return f"{c[:3]}.{c[3:6]}.{c[6:9]}-{c[9:]}" if len(c) == 11 else c

    def calcular_renda_total(self):
        """Regra única da renda da pessoa (antes repetida no formulário e no popular_demo).

        Responsável e cônjuge: renda formal + informal, como na tela da Cohapar.
        Componente: valor único informado no cadastro (vazio conta como zero).
        """
        if self.papel == self.Papel.COMPONENTE:
            return self.renda_total or Decimal("0")
        return (self.renda_formal or Decimal("0")) + (self.renda_informal or Decimal("0"))

    def save(self, *args, **kwargs):
        self.renda_total = self.calcular_renda_total()
        super().save(*args, **kwargs)

    def get_deficiencias_display(self):
        rotulos = dict(opcoes.Deficiencia.choices)
        return ", ".join(rotulos.get(d, d) for d in self.deficiencias) or "Não informado"
