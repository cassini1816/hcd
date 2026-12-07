import uuid

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from config.auditoria import Auditavel
from config.concorrencia import Versionado


class Assentamento(Auditavel, Versionado):
    class Status(models.TextChoices):
        IDENTIFICADO = "identificado", "Identificado"
        EM_CADASTRAMENTO = "em_cadastramento", "Em cadastramento"
        CADASTRADO = "cadastrado", "Cadastramento concluído"
        EM_INTERVENCAO = "em_intervencao", "Em intervenção"

    # Identificador gerado no aparelho: permite criar o registro offline e
    # sincronizar depois sem duplicar caso o envio seja repetido.
    uuid = models.UUIDField("identificador de sincronização", default=uuid.uuid4, unique=True, editable=False)
    nome = models.CharField("nome", max_length=150)
    municipio = models.CharField("município", max_length=100)
    descricao = models.TextField("descrição", blank=True)
    latitude = models.DecimalField(
        "latitude", max_digits=9, decimal_places=6, null=True, blank=True,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )
    longitude = models.DecimalField(
        "longitude", max_digits=9, decimal_places=6, null=True, blank=True,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )
    status = models.CharField("situação", max_length=20, choices=Status.choices, default=Status.IDENTIFICADO)
    data_cadastro = models.DateTimeField("data de cadastro", auto_now_add=True)

    class Meta:
        ordering = ["municipio", "nome"]
        verbose_name = "assentamento"
        verbose_name_plural = "assentamentos"

    def __str__(self):
        return f"{self.nome} ({self.municipio})"

    def clean(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValidationError("Informe latitude e longitude juntas, ou deixe as duas em branco.")

    @property
    def tem_localizacao(self):
        return self.latitude is not None and self.longitude is not None
