import re
from datetime import date

from django.core.exceptions import ValidationError


def so_digitos(valor):
    return re.sub(r"\D", "", valor or "")


def validar_cpf(valor):
    """Confere tamanho e dígitos verificadores. Retorna o CPF só com números."""
    cpf = so_digitos(valor)
    if len(cpf) != 11 or cpf == cpf[0] * 11:
        raise ValidationError("CPF inválido. Confira os 11 números.")
    for posicao in (9, 10):
        soma = sum(int(cpf[i]) * (posicao + 1 - i) for i in range(posicao))
        digito = (soma * 10) % 11 % 10
        if digito != int(cpf[posicao]):
            raise ValidationError("CPF inválido. Confira os 11 números.")
    return cpf


def validar_nis(valor):
    nis = so_digitos(valor)
    if nis and len(nis) != 11:
        raise ValidationError("O NIS tem 11 números.")
    return nis


def validar_nascimento(valor):
    if valor and valor > date.today():
        raise ValidationError("A data de nascimento não pode estar no futuro.")
    if valor and valor.year < 1900:
        raise ValidationError("Confira o ano de nascimento.")
    return valor


def validar_telefone(valor, obrigatorio=False):
    tel = so_digitos(valor)
    if not tel:
        if obrigatorio:
            raise ValidationError("Informe o telefone com DDD.")
        return ""
    if len(tel) not in (10, 11):
        raise ValidationError("Informe o telefone com DDD, por exemplo (41) 99999-9999.")
    return tel
