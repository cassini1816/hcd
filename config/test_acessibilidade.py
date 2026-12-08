"""Camada de acessibilidade no padrão gov.br / eMAG (barra, atalhos, página pública)."""
import re

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from config.views import configuracao_service_worker


class AcessibilidadeTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usuario = get_user_model().objects.create_user("tecnica", password="senha-de-teste-123")

    def test_pagina_de_acessibilidade_e_publica(self):
        # O eMAG exige que a página seja acessível a qualquer pessoa, inclusive sem login.
        resposta = self.client.get(reverse("acessibilidade"))
        self.assertEqual(resposta.status_code, 200)
        for trecho in ("Atalhos de teclado", "Alto contraste", "Tamanho do texto", "VLibras", "Encontrou alguma barreira?"):
            self.assertContains(resposta, trecho)

    def test_login_tem_a_barra_de_acessibilidade(self):
        resposta = self.client.get(reverse("login"))
        self.assertContains(resposta, 'data-a11y-contraste aria-pressed="false"')
        self.assertContains(resposta, 'aria-label="Aumentar o tamanho do texto"')
        self.assertContains(resposta, 'href="%s"' % reverse("acessibilidade"))

    def test_regioes_dos_atalhos_existem_em_todas_as_telas(self):
        self.client.force_login(self.usuario)
        for nome in ("home", "assentamentos:lista", "familias:nova", "pendencias"):
            with self.subTest(tela=nome):
                html = self.client.get(reverse(nome)).content.decode()
                for alvo in ("conteudo", "menu", "rodape"):
                    self.assertIn(f'href="#{alvo}"', html)
                    self.assertRegex(html, rf'id="{alvo}"[^>]*tabindex="-1"')
                # Preferências aplicadas no <head>, antes da pintura (sem "piscar" o visual padrão).
                cabeca = html.split("</head>")[0]
                self.assertIn('localStorage.getItem("a11y-contraste")', cabeca)

    def test_busca_existe_nas_listas_para_o_atalho_alt_3(self):
        self.client.force_login(self.usuario)
        for nome in ("assentamentos:lista", "familias:lista"):
            with self.subTest(tela=nome):
                self.assertContains(self.client.get(reverse(nome)), 'id="busca"')

    def test_emojis_do_menu_sao_decorativos(self):
        # Sem aria-hidden, o leitor de tela anuncia "alfinete", "família" etc. antes do nome do menu.
        self.client.force_login(self.usuario)
        html = self.client.get(reverse("home")).content.decode()
        menu = re.search(r'<nav class="menu".*?</nav>', html, re.S).group(0)
        for emoji in ("📍", "👪", "🔄"):
            self.assertIn(f'<span aria-hidden="true">{emoji}</span>', menu)

    def test_pagina_de_acessibilidade_funciona_offline(self):
        self.assertIn(reverse("acessibilidade"), configuracao_service_worker()["paginas"])
