from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Assentamento


class AssentamentoTestCase(TestCase):
    def setUp(self):
        self.usuario = User.objects.create_user("tecnico", password="senha-de-teste-123")
        self.client.force_login(self.usuario)

    def test_cadastrar_assentamento(self):
        resp = self.client.post(reverse("assentamentos:novo"), {
            "nome": "Vila Fictícia", "municipio": "Curitiba", "status": "identificado",
            "descricao": "", "latitude": "-25.428400", "longitude": "-49.273300",
        })
        a = Assentamento.objects.get()
        self.assertRedirects(resp, reverse("assentamentos:detalhe", args=[a.pk]))
        self.assertTrue(a.tem_localizacao)

    def test_campos_obrigatorios(self):
        resp = self.client.post(reverse("assentamentos:novo"), {"nome": "", "municipio": "", "status": "identificado"})
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(Assentamento.objects.exists())
        self.assertContains(resp, 'aria-invalid="true"')

    def test_latitude_sem_longitude_rejeitada(self):
        self.client.post(reverse("assentamentos:novo"), {
            "nome": "Vila", "municipio": "Curitiba", "status": "identificado", "latitude": "-25.4",
        })
        self.assertFalse(Assentamento.objects.exists())

    def test_coordenada_fora_do_intervalo(self):
        self.client.post(reverse("assentamentos:novo"), {
            "nome": "Vila", "municipio": "Curitiba", "status": "identificado",
            "latitude": "-95", "longitude": "-49",
        })
        self.assertFalse(Assentamento.objects.exists())

    def test_consulta_com_busca_e_mapa(self):
        Assentamento.objects.create(nome="Jardim Teste", municipio="Londrina", latitude=-23.3, longitude=-51.16)
        Assentamento.objects.create(nome="Vila Sem Ponto", municipio="Maringá")
        resp = self.client.get(reverse("assentamentos:lista"), {"q": "londrina"})
        self.assertContains(resp, "Jardim Teste")
        self.assertNotContains(resp, "Vila Sem Ponto")
        pontos = self.client.get(reverse("assentamentos:mapa_json")).json()["pontos"]
        self.assertEqual([p["nome"] for p in pontos], ["Jardim Teste"])

    def test_busca_htmx_devolve_somente_resultados(self):
        resp = self.client.get(reverse("assentamentos:lista"), HTTP_HX_REQUEST="true")
        self.assertNotContains(resp, "<html")

    def test_paginacao_de_20(self):
        Assentamento.objects.bulk_create(Assentamento(nome=f"A{i:03}", municipio="X") for i in range(45))
        resp = self.client.get(reverse("assentamentos:lista"))
        self.assertEqual(len(resp.context["pagina"].object_list), 20)

    def test_conteudo_malicioso_e_escapado(self):
        a = Assentamento.objects.create(nome="<script>alert(1)</script>", municipio="X")
        resp = self.client.get(reverse("assentamentos:detalhe", args=[a.pk]))
        self.assertNotContains(resp, "<script>alert(1)</script>")
        self.assertContains(resp, "&lt;script&gt;")


class AcessoTestCase(TestCase):
    def test_paginas_exigem_login(self):
        for nome in ["assentamentos:lista", "assentamentos:novo", "assentamentos:mapa_json"]:
            resp = self.client.get(reverse(nome))
            self.assertEqual(resp.status_code, 302, nome)
            self.assertIn(reverse("login"), resp["Location"])


class ConcorrenciaAssentamentoTestCase(TestCase):
    def test_versao_antiga_nao_sobrescreve(self):
        usuario = User.objects.create_user("tecnico", password="senha-de-teste-123")
        self.client.force_login(usuario)
        a = Assentamento.objects.create(nome="Original", municipio="X")
        versao_antiga = str(a.versao)
        Assentamento.objects.filter(pk=a.pk).update(nome="Corrigido")
        a.refresh_from_db()
        a.save()  # gera nova versão
        resp = self.client.post(reverse("assentamentos:editar", args=[a.pk]), {
            "nome": "Cópia antiga", "municipio": "X", "status": "identificado", "versao": versao_antiga,
        })
        self.assertContains(resp, "depois que você o abriu")
        a.refresh_from_db()
        self.assertEqual(a.nome, "Corrigido")


class EdicaoAssentamentoTestCase(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create_user("tecnico", password="senha-de-teste-123"))
        self.a = Assentamento.objects.create(nome="Vila", municipio="Curitiba")

    def test_editar_com_versao_atual(self):
        resp = self.client.post(reverse("assentamentos:editar", args=[self.a.pk]), {
            "nome": "Vila Renomeada", "municipio": "Curitiba", "status": "em_cadastramento", "versao": "1",
        })
        self.assertRedirects(resp, reverse("assentamentos:detalhe", args=[self.a.pk]))
        self.a.refresh_from_db()
        self.assertEqual((self.a.nome, self.a.status, self.a.versao), ("Vila Renomeada", "em_cadastramento", 2))
        self.assertEqual(self.a.atualizado_por.username, "tecnico")

    def test_sincronizacao_com_dados_invalidos_devolve_erros_por_campo(self):
        import json
        import uuid
        r = self.client.post(reverse("sincronizar"), content_type="application/json", data=json.dumps({
            "tipo": "assentamento", "uuid": str(uuid.uuid4()), "dados": {"nome": "", "municipio": "", "status": "x"},
        }))
        self.assertEqual(r.status_code, 422)
        self.assertEqual(set(r.json()["erros"]), {"nome", "municipio", "status"})
