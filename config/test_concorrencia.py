"""Testes unitários e de integração do controle de concorrência (config/concorrencia.py)."""
import json
import uuid
from unittest import mock

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from assentamentos.models import Assentamento
from config.concorrencia import ConflitoDeVersao, ControleVersaoMixin


class VersionadoTestCase(TestCase):
    """Camada do banco: UPDATE ... WHERE versao = <lida>."""

    def test_cada_gravacao_incrementa_a_versao(self):
        a = Assentamento.objects.create(nome="A", municipio="X")
        self.assertEqual(a.versao, 1)
        a.save()
        a.save()
        a.refresh_from_db()
        self.assertEqual(a.versao, 3)

    def test_copia_desatualizada_nao_grava(self):
        a = Assentamento.objects.create(nome="Original", municipio="X")
        copia_antiga = Assentamento.objects.get(pk=a.pk)
        a.nome = "Corrigido"
        a.save()
        copia_antiga.nome = "Cópia antiga"
        with self.assertRaises(ConflitoDeVersao):
            copia_antiga.save()
        a.refresh_from_db()
        self.assertEqual((a.nome, a.versao), ("Corrigido", 2))

    def test_conflito_nao_deixa_gravacao_pela_metade(self):
        a = Assentamento.objects.create(nome="Original", municipio="X")
        copia = Assentamento.objects.get(pk=a.pk)
        a.save()
        copia.municipio = "Y"
        with self.assertRaises(ConflitoDeVersao):
            copia.save()
        self.assertEqual(Assentamento.objects.get(pk=a.pk).municipio, "X")


def _salva_outra_pessoa_no_meio(original):
    """Simula outra gravação entre a validação do formulário e o save (condição de corrida)."""
    def clean(self):
        dados = original(self)
        if self.instance.pk:
            type(self.instance).objects.get(pk=self.instance.pk).save()
        return dados
    return clean


class CorridaTestCase(TestCase):
    """Integração: tela e sincronização tratam a corrida sem erro 500 e sem perder dados."""

    def setUp(self):
        self.client.force_login(User.objects.create_user("tecnico", password="senha-de-teste-123"))
        self.a = Assentamento.objects.create(nome="Original", municipio="X")
        self.corrida = mock.patch.object(
            ControleVersaoMixin, "clean", _salva_outra_pessoa_no_meio(ControleVersaoMixin.clean))

    def test_tela_mostra_conflito(self):
        with self.corrida:
            resp = self.client.post(reverse("assentamentos:editar", args=[self.a.pk]), {
                "nome": "Minha versão", "municipio": "X", "status": "identificado", "versao": "1",
            })
        self.assertContains(resp, "depois que você o abriu")
        self.assertEqual(Assentamento.objects.get(pk=self.a.pk).nome, "Original")

    def test_sincronizacao_devolve_422(self):
        with self.corrida:
            r = self.client.post(reverse("sincronizar"), content_type="application/json", data=json.dumps({
                "tipo": "assentamento", "uuid": str(self.a.uuid),
                "dados": {"nome": "Minha versão", "municipio": "X", "status": "identificado", "versao": "1"},
            }))
        self.assertEqual(r.status_code, 422)
        self.assertIn("__all__", r.json()["erros"])

    def test_reenvio_sem_versao_de_registro_novo_continua_idempotente(self):
        item = uuid.uuid4()
        dados = {"nome": "Nova", "municipio": "X", "status": "identificado"}
        for _ in range(2):
            r = self.client.post(reverse("sincronizar"), content_type="application/json",
                                 data=json.dumps({"tipo": "assentamento", "uuid": str(item), "dados": dados}))
            self.assertEqual(r.status_code, 200)
        self.assertEqual(Assentamento.objects.filter(uuid=item).count(), 1)


class ServiceWorkerTestCase(TestCase):
    """O service worker recebe do servidor a lista de arquivos e páginas para uso offline."""

    def configuracao(self):
        corpo = self.client.get("/sw.js").content.decode()
        primeira_linha = corpo.split("\n", 1)[0]
        return json.loads(primeira_linha.removeprefix("self.COHAPAR = ").removesuffix(";"))

    def test_inclui_todos_os_scripts_inclusive_o_do_cadastro(self):
        estaticos = self.configuracao()["estaticos"]
        for arquivo in ("/static/js/cadastro.js", "/static/js/offline.js", "/static/css/app.css",
                        "/static/vendor/leaflet/leaflet.js", "/manifest.webmanifest"):
            self.assertIn(arquivo, estaticos)
        self.assertNotIn("/static/js/sw.js", estaticos)

    def test_paginas_vem_das_rotas(self):
        config = self.configuracao()
        self.assertIn(reverse("familias:nova"), config["paginas"])
        self.assertIn(reverse("sincronizar"), config["nuncaGuardar"])
        self.assertIn(reverse("login"), config["nuncaGuardar"])

    def test_versao_muda_quando_um_arquivo_muda(self):
        antes = self.configuracao()["versao"]
        self.assertEqual(antes, self.configuracao()["versao"])  # estável sem mudança
        from config import views
        original = views.ARQUIVO_SW.read_bytes()
        with mock.patch("pathlib.Path.read_bytes", lambda p: original + b"//x" if p == views.ARQUIVO_SW else open(p, "rb").read()):
            self.assertNotEqual(antes, self.configuracao()["versao"])
