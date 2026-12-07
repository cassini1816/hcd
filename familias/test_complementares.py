"""Testes que fecham lacunas apontadas pela medição de cobertura.
Cada um verifica um comportamento real que antes não tinha teste."""
import json
from datetime import date
from io import StringIO
from unittest import mock

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from assentamentos.models import Assentamento
from config.concorrencia import ControleVersaoMixin
from config.test_concorrencia import _salva_outra_pessoa_no_meio

from .models import Familia
from .tests import BaseTestCase, dados_familia
from .validadores import validar_cpf, validar_nascimento, validar_nis, validar_telefone


class ValidadoresBordaTestCase(TestCase):
    def test_nis(self):
        self.assertEqual(validar_nis("123.45678.90-1"), "12345678901")
        self.assertEqual(validar_nis(""), "")
        with self.assertRaises(ValidationError):
            validar_nis("123")

    def test_nascimento_muito_antigo(self):
        with self.assertRaises(ValidationError):
            validar_nascimento(date(1890, 1, 1))
        self.assertEqual(validar_nascimento(date(1990, 1, 1)), date(1990, 1, 1))

    def test_telefone(self):
        self.assertEqual(validar_telefone("(41) 3333-4444"), "4133334444")
        self.assertEqual(validar_telefone(""), "")
        with self.assertRaises(ValidationError):
            validar_telefone("", obrigatorio=True)
        with self.assertRaises(ValidationError):
            validar_telefone("9999")


class CamposCondicionaisTestCase(BaseTestCase):
    def post(self, **extra):
        return self.client.post(reverse("familias:nova"), dados_familia(self.assentamento, **extra))

    def test_cep_formatado_e_invalido(self):
        self.post(cep="80000000")
        self.assertEqual(Familia.objects.get().cep, "80000-000")
        resp = self.post(codigo_familiar="F-2", cep="123", **{"resp-cpf": "52998224725"})
        self.assertIn("cep", resp.context["cadastro"].erros())

    def test_tipo_construcao_outro_exige_descricao(self):
        resp = self.post(tipo_construcao="outro")
        self.assertIn("tipo_construcao_outro", resp.context["cadastro"].erros())

    def test_beneficios_exigem_valor(self):
        resp = self.post(recebe_bpc="True", recebe_bolsa_familia="True", outro_beneficio="Auxílio municipal")
        erros = resp.context["cadastro"].erros()
        for campo in ("valor_bpc", "valor_bolsa_familia", "valor_outro_beneficio"):
            self.assertIn(campo, erros)

    def test_valor_de_outro_beneficio_descartado_sem_beneficio(self):
        self.post(valor_outro_beneficio="100")
        self.assertIsNone(Familia.objects.get().valor_outro_beneficio)


class ConflitoFamiliaTestCase(BaseTestCase):
    """A correção de concorrência também vale para o cadastro de famílias."""

    def setUp(self):
        super().setUp()
        self.client.post(reverse("familias:nova"), dados_familia(self.assentamento))
        self.familia = Familia.objects.get()
        self.corrida = mock.patch.object(
            ControleVersaoMixin, "clean", _salva_outra_pessoa_no_meio(ControleVersaoMixin.clean))

    def test_tela_mostra_conflito_e_nao_grava_pessoas(self):
        with self.corrida:
            resp = self.client.post(reverse("familias:editar", args=[self.familia.pk]),
                                    dados_familia(self.assentamento, **{"resp-nome": "Outro nome", "versao": "1"}))
        self.assertContains(resp, "depois que você o abriu")
        # transação: nem a família nem as pessoas foram alteradas
        self.assertEqual(self.familia.responsavel.nome, "Maria Exemplo")

    def test_sincronizacao_devolve_422(self):
        with self.corrida:
            r = self.client.post(reverse("sincronizar"), content_type="application/json", data=json.dumps({
                "tipo": "familia", "uuid": str(self.familia.uuid),
                "dados": dados_familia(self.assentamento, versao="1"),
            }))
        self.assertEqual(r.status_code, 422)


class PaginasTestCase(BaseTestCase):
    def test_paginas_gerais(self):
        resp = self.client.get(reverse("home"))
        self.assertContains(resp, "1 assentamento")
        self.assertEqual(self.client.get(reverse("pendencias")).status_code, 200)
        self.assertEqual(self.client.get(reverse("offline")).status_code, 200)
        manifest = json.loads(self.client.get(reverse("manifest")).content)
        self.assertEqual(manifest["start_url"], "/")

    def test_atalho_cadastrar_familia_no_assentamento(self):
        resp = self.client.get(reverse("familias:nova"), {"assentamento": str(self.assentamento.uuid)})
        self.assertEqual(resp.context["form"].initial["assentamento"], self.assentamento)

    def test_filtro_por_assentamento_e_busca_htmx(self):
        self.client.post(reverse("familias:nova"), dados_familia(self.assentamento))
        outro = Assentamento.objects.create(nome="Outro", municipio="X")
        resp = self.client.get(reverse("familias:lista"), {"assentamento": outro.pk}, HTTP_HX_REQUEST="true")
        self.assertNotContains(resp, "F-001")
        self.assertNotContains(resp, "<html")

    def test_sincronizacao_rejeita_dados_que_nao_sao_objeto(self):
        r = self.client.post(reverse("sincronizar"), content_type="application/json",
                             data=json.dumps({"tipo": "familia", "uuid": "1" * 32, "dados": ["x"]}))
        self.assertEqual(r.status_code, 400)


class AdminTestCase(BaseTestCase):
    def test_admin_registra_autoria(self):
        admin = User.objects.create_superuser("admin", password="senha-de-teste-123")
        self.client.force_login(admin)
        self.client.post(reverse("admin:assentamentos_assentamento_add"),
                         {"nome": "Pelo admin", "municipio": "X", "status": "identificado"})
        self.assertEqual(Assentamento.objects.get(nome="Pelo admin").criado_por, admin)


class PopularDemoTestCase(TestCase):
    """O comando de demonstração gera dados coerentes com as regras do cadastro."""

    def test_gera_dados_validos_e_nao_duplica(self):
        call_command("popular_demo", familias=2, stdout=StringIO())
        call_command("popular_demo", familias=2, stdout=StringIO())  # idempotente
        self.assertEqual(Assentamento.objects.count(), 5)
        self.assertEqual(Familia.objects.count(), 10)
        for familia in Familia.objects.prefetch_related("pessoas"):
            responsavel = familia.responsavel
            self.assertIsNotNone(responsavel)
            self.assertEqual(validar_cpf(responsavel.cpf), responsavel.cpf)  # CPF fictício, mas válido
            self.assertEqual(familia.quantidade_moradores, familia.pessoas.count())
            self.assertEqual(familia.renda_familiar, responsavel.renda_total)
            if familia.situacao_propriedade == "alugada":
                self.assertIsNotNone(familia.valor_aluguel)
