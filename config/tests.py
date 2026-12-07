from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from .login import LIMITE


class LimiteDeLoginTestCase(TestCase):
    def setUp(self):
        cache.clear()
        User.objects.create_user("tecnico", password="senha-correta-123")

    def tentar(self, senha, usuario="tecnico", ip="10.0.0.1"):
        return self.client.post(reverse("login"), {"username": usuario, "password": senha}, REMOTE_ADDR=ip)

    def test_bloqueia_apos_varias_falhas_mesmo_com_a_senha_certa(self):
        for _ in range(LIMITE):
            self.assertEqual(self.tentar("errada").status_code, 200)
        resp = self.tentar("senha-correta-123")
        self.assertEqual(resp.status_code, 429)
        self.assertContains(resp, "bloqueado por 15 minutos", status_code=429)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_bloqueio_por_usuario_vale_de_outro_ip(self):
        for i in range(LIMITE):
            self.tentar("errada", ip=f"10.0.0.{i}")
        self.assertEqual(self.tentar("senha-correta-123", ip="10.9.9.9").status_code, 429)

    def test_bloqueio_por_ip_vale_para_varios_usuarios(self):
        for i in range(LIMITE):
            self.tentar("errada", usuario=f"inexistente{i}")
        self.assertEqual(self.tentar("senha-correta-123").status_code, 429)

    def test_login_correto_antes_do_limite_funciona_e_zera_contador(self):
        for _ in range(LIMITE - 1):
            self.tentar("errada", ip="10.0.0.2")
        self.assertEqual(self.tentar("senha-correta-123", ip="10.0.0.3").status_code, 302)
        self.client.logout()
        self.assertEqual(self.tentar("errada", ip="10.0.0.4").status_code, 200)

    def test_mensagem_nao_revela_se_usuario_existe(self):
        for _ in range(LIMITE):
            self.tentar("errada", usuario="naoexiste", ip="10.1.1.1")
        a = self.tentar("x", usuario="naoexiste", ip="10.2.2.2").content
        for _ in range(LIMITE):
            self.tentar("errada", usuario="tecnico", ip="10.3.3.3")
        b = self.tentar("x", usuario="tecnico", ip="10.4.4.4").content
        self.assertIn("bloqueado".encode(), a)
        self.assertIn("bloqueado".encode(), b)
