"""
Listas de opções do cadastro, espelhando o "Cadastro de Pretendentes" da Cohapar.

ATENÇÃO: as telas de referência mostram os rótulos dos campos, mas não o conteúdo
de todas as listas suspensas. As listas marcadas com [CONFERIR] foram montadas a
partir de padrões públicos (IBGE / CadÚnico) e devem ser conferidas com as opções
do sistema da Cohapar antes do uso com dados reais. Alterar rótulos aqui não exige
migração; alterar ou remover chaves exige.
"""
from django.db import models


class Genero(models.TextChoices):  # [CONFERIR]
    FEMININO = "feminino", "Feminino"
    MASCULINO = "masculino", "Masculino"
    OUTRO = "outro", "Outro"
    NAO_INFORMADO = "nao_informado", "Prefere não informar"


class Raca(models.TextChoices):  # classificação do IBGE
    BRANCA = "branca", "Branca"
    PRETA = "preta", "Preta"
    PARDA = "parda", "Parda"
    AMARELA = "amarela", "Amarela"
    INDIGENA = "indigena", "Indígena"
    NAO_DECLARADA = "nao_declarada", "Não declarada"


class Escolaridade(models.TextChoices):  # [CONFERIR]
    SEM = "sem", "Sem escolaridade"
    FUNDAMENTAL_INCOMPLETO = "fund_inc", "Ensino fundamental incompleto"
    FUNDAMENTAL_COMPLETO = "fund_comp", "Ensino fundamental completo"
    MEDIO_INCOMPLETO = "medio_inc", "Ensino médio incompleto"
    MEDIO_COMPLETO = "medio_comp", "Ensino médio completo"
    SUPERIOR_INCOMPLETO = "sup_inc", "Ensino superior incompleto"
    SUPERIOR_COMPLETO = "sup_comp", "Ensino superior completo"
    POS = "pos", "Pós-graduação"


class EstadoCivil(models.TextChoices):  # [CONFERIR]
    SOLTEIRO = "solteiro", "Solteiro(a)"
    CASADO = "casado", "Casado(a)"
    SEPARADO = "separado", "Separado(a)"
    DIVORCIADO = "divorciado", "Divorciado(a)"
    VIUVO = "viuvo", "Viúvo(a)"


class SituacaoConjugal(models.TextChoices):  # [CONFERIR]
    COM_COMPANHEIRO = "com_companheiro", "Vive com cônjuge ou companheiro(a)"
    SEM_COMPANHEIRO = "sem_companheiro", "Não vive com cônjuge ou companheiro(a)"


class SituacaoRenda(models.TextChoices):  # [CONFERIR]
    ATIVA = "ativa", "Trabalhando atualmente"
    DESEMPREGADO = "desempregado", "Desempregado(a)"
    AFASTADO = "afastado", "Afastado(a) / em auxílio"
    APOSENTADO = "aposentado", "Aposentado(a)"
    PENSIONISTA = "pensionista", "Pensionista"


class RamoAtividade(models.TextChoices):  # [CONFERIR]
    AGROPECUARIA = "agropecuaria", "Agropecuária"
    INDUSTRIA = "industria", "Indústria"
    CONSTRUCAO = "construcao", "Construção civil"
    COMERCIO = "comercio", "Comércio"
    SERVICOS = "servicos", "Serviços"
    DOMESTICO = "domestico", "Serviço doméstico"
    RECICLAGEM = "reciclagem", "Coleta de recicláveis"
    PUBLICO = "publico", "Serviço público"
    OUTRO = "outro", "Outro"


class Parentesco(models.TextChoices):  # [CONFERIR] parentesco em relação ao responsável
    FILHO = "filho", "Filho(a)"
    ENTEADO = "enteado", "Enteado(a)"
    NETO = "neto", "Neto(a) / bisneto(a)"
    PAI_MAE = "pai_mae", "Pai / mãe"
    SOGRO = "sogro", "Sogro(a)"
    IRMAO = "irmao", "Irmão / irmã"
    GENRO_NORA = "genro_nora", "Genro / nora"
    OUTRO_PARENTE = "outro_parente", "Outro parente"
    NAO_PARENTE = "nao_parente", "Não parente"


class Deficiencia(models.TextChoices):  # conforme tela da Cohapar
    NAO = "nao", "Não"
    CADEIRANTE = "cadeirante", "Cadeirante"
    NANISMO = "nanismo", "Nanismo"
    AUDITIVA_MUDEZ = "auditiva_mudez", "Auditiva – mudez"
    FISICA = "fisica", "Física"
    VISUAL = "visual", "Visual"
    AUDITIVA_SURDEZ = "auditiva_surdez", "Auditiva – surdez"
    INTELECTUAL = "intelectual", "Intelectual"
    TEA = "tea", "TEA (Transtorno do Espectro Autista)"


class Interesse(models.TextChoices):  # conforme tela da Cohapar
    MORADIA_URBANA = "moradia_urbana", "Moradia urbana"
    MORADIA_RURAL = "moradia_rural", "Moradia rural"
    LOTE = "lote", "Lote"
    REGULARIZACAO = "regularizacao", "Regularização fundiária"


class Procedencia(models.TextChoices):
    URBANA = "urbana", "Urbana"
    RURAL = "rural", "Rural"


class SituacaoPropriedade(models.TextChoices):  # [CONFERIR]
    PROPRIA = "propria", "Própria"
    ALUGADA = "alugada", "Alugada"
    CEDIDA = "cedida", "Cedida"
    OCUPACAO = "ocupacao", "Ocupação irregular"
    FINANCIADA = "financiada", "Financiada"
    OUTRA = "outra", "Outra"


class TipoConstrucao(models.TextChoices):  # [CONFERIR]
    ALVENARIA = "alvenaria", "Alvenaria"
    MADEIRA = "madeira", "Madeira"
    MISTA = "mista", "Mista (alvenaria e madeira)"
    MATERIAL_APROVEITADO = "aproveitado", "Material aproveitado"
    OUTRO = "outro", "Outro"


class FonteEnergia(models.TextChoices):  # [CONFERIR]
    REDE_MEDIDOR = "rede_medidor", "Rede elétrica com medidor próprio"
    REDE_COMPARTILHADA = "rede_compartilhada", "Rede elétrica com medidor compartilhado"
    REDE_SEM_MEDIDOR = "rede_sem_medidor", "Rede elétrica sem medidor"
    OUTRA = "outra", "Outra fonte (gerador, solar…)"
    NENHUMA = "nenhuma", "Não possui"


class AbastecimentoAgua(models.TextChoices):  # [CONFERIR]
    REDE_HIDROMETRO = "rede_hidrometro", "Rede geral com hidrômetro"
    REDE_SEM_HIDROMETRO = "rede_sem_hidrometro", "Rede geral sem hidrômetro"
    POCO = "poco", "Poço ou nascente"
    CISTERNA = "cisterna", "Cisterna"
    CARRO_PIPA = "carro_pipa", "Carro-pipa"
    OUTRO = "outro", "Outro"


class Conservacao(models.TextChoices):  # [CONFERIR]
    BOA = "boa", "Boa"
    REGULAR = "regular", "Regular"
    RUIM = "ruim", "Ruim / precária"


class DeclaracaoBens(models.TextChoices):  # texto da Cohapar
    NAO_PROPRIETARIO = "nao_proprietario", (
        "O inscrito declara NÃO ser proprietário, cessionário ou promitente comprador de imóvel residencial."
    )
    PROPRIETARIO = "proprietario", (
        "O inscrito declara SER proprietário, cessionário ou promitente comprador de imóvel residencial."
    )
