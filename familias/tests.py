"""Testes do cadastro de famílias. Todos os dados são fictícios; CPFs são gerados
matematicamente válidos e não pertencem a pessoas reais conhecidas."""
import json
import uuid
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import reverse

from assentamentos.models import Assentamento

from .models import Familia, Pessoa
from .validadores import validar_cpf


def gerar_cpf(base):
    """CPF válido a partir de 9 dígitos (apenas para testes)."""
    d = [int(c) for c in f"{base:09d}"]
    for pos in (9, 10):
        soma = sum(d[i] * (pos + 1 - i) for i in range(pos))
        d.append((soma * 10) % 11 % 10)
    return "".join(map(str, d))


CPF_A, CPF_B, CPF_C, CPF_D = (gerar_cpf(n) for n in (123456780, 223456781, 323456782, 423456783))


def dados_familia(assentamento, **extra):
    """POST mínimo válido de um cadastro completo (sem cônjuge e sem componentes)."""
    d = {
        "assentamento": str(assentamento.uuid),
        "codigo_familiar": "F-001",
        "endereco": "Rua Fictícia", "numero": "S/N", "bairro": "Vila Teste",
        "tempo_residencia_imovel": "3", "tempo_residencia_municipio": "10",
        "celular": "(41) 99999-0000",
        "procedencia": "urbana", "situacao_propriedade": "ocupacao",
        "rede_esgoto": "False", "coleta_lixo": "True", "separacao_reciclaveis": "False",
        "reaproveitamento_materiais": "False", "recebe_bpc": "False", "recebe_bolsa_familia": "False",
        "declaracao_bens": "nao_proprietario",
        "possui_conjuge": "False",
        "resp-cpf": CPF_A, "resp-nome": "Maria Exemplo", "resp-nome_mae": "Ana Exemplo",
        "resp-genero": "feminino", "resp-data_nascimento": "1985-04-10", "resp-raca": "parda",
        "resp-deficiencias": ["nao"], "resp-escolaridade": "medio_comp", "resp-estado_civil": "solteiro",
        "resp-renda_formal": "1200.00", "resp-renda_informal": "300.50",
        "comp-TOTAL_FORMS": "0", "comp-INITIAL_FORMS": "0", "comp-MIN_NUM_FORMS": "0", "comp-MAX_NUM_FORMS": "30",
    }
    d.update(extra)
    return d


def conjuge(**extra):
    d = {
        "possui_conjuge": "True",
        "conj-cpf": CPF_B, "conj-nome": "José Exemplo", "conj-nome_mae": "Rita Exemplo",
        "conj-genero": "masculino", "conj-data_nascimento": "1983-01-20", "conj-raca": "preta",
        "conj-deficiencias": ["nao"], "conj-escolaridade": "fund_comp", "conj-renda_informal": "800",
    }
    d.update(extra)
    return d


def componente(i, **extra):
    d = {
        f"comp-{i}-nome": f"Criança Exemplo {i}", f"comp-{i}-data_nascimento": "2015-06-01",
        f"comp-{i}-parentesco": "filho", f"comp-{i}-genero": "feminino", f"comp-{i}-raca": "parda",
        f"comp-{i}-escolaridade": "fund_inc", f"comp-{i}-deficiencias": ["nao"],
    }
    d.update(extra)
    return d


class BaseTestCase(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create_user("tecnico", password="senha-de-teste-123"))
        self.assentamento = Assentamento.objects.create(nome="Vila Teste", municipio="Curitiba")


class ValidadoresTestCase(TestCase):
    def test_cpf(self):
        self.assertEqual(validar_cpf(f"{CPF_A[:3]}.{CPF_A[3:6]}.{CPF_A[6:9]}-{CPF_A[9:]}"), CPF_A)
        for invalido in ("11111111111", "123", CPF_A[:-1] + str((int(CPF_A[-1]) + 1) % 10)):
            with self.assertRaises(Exception):
                validar_cpf(invalido)


class CadastroFamiliaTestCase(BaseTestCase):
    def test_cadastro_minimo(self):
        resp = self.client.post(reverse("familias:nova"), dados_familia(self.assentamento))
        familia = Familia.objects.get()
        self.assertRedirects(resp, reverse("familias:detalhe", args=[familia.pk]))
        self.assertEqual(familia.codigo_familiar, "F-001")
        self.assertEqual(familia.assentamento, self.assentamento)
        self.assertEqual(familia.quantidade_moradores, 1)
        self.assertEqual(familia.renda_familiar, Decimal("1500.50"))
        self.assertEqual(familia.responsavel.cpf, CPF_A)

    def test_cadastro_completo_com_conjuge_e_componentes(self):
        dados = dados_familia(self.assentamento, **conjuge(), **componente(0), **componente(1, **{"comp-1-renda_total": "200"}))
        dados["comp-TOTAL_FORMS"] = "2"
        self.client.post(reverse("familias:nova"), dados)
        familia = Familia.objects.get()
        self.assertEqual(familia.quantidade_moradores, 4)
        # Renda familiar = titular + cônjuge (componentes não entram, como na Cohapar).
        self.assertEqual(familia.renda_familiar, Decimal("2300.50"))
        self.assertEqual(len(familia.componentes), 2)

    def test_codigo_familiar_unico(self):
        self.client.post(reverse("familias:nova"), dados_familia(self.assentamento))
        resp = self.client.post(reverse("familias:nova"), dados_familia(self.assentamento, **{"resp-cpf": CPF_C, "codigo_familiar": "f-001"}))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Já existe uma família com este código")
        self.assertEqual(Familia.objects.count(), 1)

    def test_cpf_responsavel_nao_pode_repetir_em_outra_familia(self):
        self.client.post(reverse("familias:nova"), dados_familia(self.assentamento))
        resp = self.client.post(reverse("familias:nova"), dados_familia(self.assentamento, codigo_familiar="F-002"))
        self.assertContains(resp, "já é responsável por outra família")

    def test_cpf_repetido_na_mesma_familia(self):
        dados = dados_familia(self.assentamento, **conjuge(**{"conj-cpf": CPF_A}))
        resp = self.client.post(reverse("familias:nova"), dados)
        self.assertContains(resp, "mesmo CPF foi informado para mais de uma pessoa")
        self.assertFalse(Familia.objects.exists())

    def test_assentamento_obrigatorio_e_existente(self):
        dados = dados_familia(self.assentamento)
        dados["assentamento"] = str(uuid.uuid4())
        resp = self.client.post(reverse("familias:nova"), dados)
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(Familia.objects.exists())

    def test_campos_obrigatorios_do_responsavel(self):
        dados = dados_familia(self.assentamento, **{"resp-nome": "", "resp-cpf": "", "resp-nome_mae": ""})
        resp = self.client.post(reverse("familias:nova"), dados)
        self.assertFalse(Familia.objects.exists())
        for campo in ("resp-nome", "resp-cpf", "resp-nome_mae"):
            self.assertIn(campo, resp.context["cadastro"].erros())

    def test_valor_do_aluguel_exigido_quando_alugada(self):
        resp = self.client.post(reverse("familias:nova"), dados_familia(self.assentamento, situacao_propriedade="alugada"))
        self.assertContains(resp, "Informe o valor do aluguel")

    def test_valor_do_aluguel_descartado_quando_nao_alugada(self):
        self.client.post(reverse("familias:nova"), dados_familia(self.assentamento, valor_aluguel="500"))
        self.assertIsNone(Familia.objects.get().valor_aluguel)

    def test_deficiencia_nao_e_exclusiva_e_fisica_exige_detalhe(self):
        resp = self.client.post(reverse("familias:nova"), dados_familia(self.assentamento, **{"resp-deficiencias": ["nao", "visual"]}))
        self.assertIn("resp-deficiencias", resp.context["cadastro"].erros())
        resp = self.client.post(reverse("familias:nova"), dados_familia(self.assentamento, **{"resp-deficiencias": ["fisica"]}))
        self.assertIn("resp-deficiencia_fisica_detalhe", resp.context["cadastro"].erros())

    def test_nascimento_no_futuro_rejeitado(self):
        resp = self.client.post(reverse("familias:nova"), dados_familia(self.assentamento, **{"resp-data_nascimento": "2999-01-01"}))
        self.assertIn("resp-data_nascimento", resp.context["cadastro"].erros())


class AtualizacaoFamiliaTestCase(BaseTestCase):
    def setUp(self):
        super().setUp()
        dados = dados_familia(self.assentamento, **conjuge(), **componente(0))
        dados["comp-TOTAL_FORMS"] = "1"
        self.client.post(reverse("familias:nova"), dados)
        self.familia = Familia.objects.get()

    def dados_edicao(self, **extra):
        comp = self.familia.componentes[0]
        dados = dados_familia(self.assentamento, **conjuge(), **componente(0), **{
            "comp-0-id": str(comp.pk), "comp-TOTAL_FORMS": "1", "comp-INITIAL_FORMS": "1",
        })
        dados.update(extra)
        return dados

    def test_atualizar_preserva_vinculo_e_pessoas(self):
        resp = self.client.post(reverse("familias:editar", args=[self.familia.pk]),
                                self.dados_edicao(**{"resp-nome": "Maria Exemplo Silva"}))
        self.assertRedirects(resp, reverse("familias:detalhe", args=[self.familia.pk]))
        self.familia.refresh_from_db()
        self.assertEqual(self.familia.assentamento, self.assentamento)
        self.assertEqual(self.familia.responsavel.nome, "Maria Exemplo Silva")
        self.assertEqual(Pessoa.objects.count(), 3)

    def test_tela_de_edicao_ja_vem_com_assentamento_selecionado(self):
        resp = self.client.get(reverse("familias:editar", args=[self.familia.pk]))
        self.assertContains(resp, f'<option value="{self.assentamento.uuid}" selected>', html=False)

    def test_edicao_sem_assentamento_nao_remove_vinculo(self):
        resp = self.client.post(reverse("familias:editar", args=[self.familia.pk]), self.dados_edicao(assentamento=""))
        self.assertEqual(resp.status_code, 200)
        self.familia.refresh_from_db()
        self.assertEqual(self.familia.assentamento, self.assentamento)

    def test_remover_conjuge_e_componente(self):
        dados = self.dados_edicao(possui_conjuge="False", **{"comp-0-DELETE": "on"})
        self.client.post(reverse("familias:editar", args=[self.familia.pk]), dados)
        self.familia.refresh_from_db()
        self.assertIsNone(self.familia.conjuge)
        self.assertEqual(self.familia.componentes, [])
        self.assertEqual(self.familia.quantidade_moradores, 1)
        self.assertEqual(self.familia.renda_familiar, Decimal("1500.50"))

    def test_consulta_por_codigo_nome_e_cpf(self):
        for termo in ("f-001", "maria", CPF_A):
            resp = self.client.get(reverse("familias:lista"), {"q": termo})
            self.assertContains(resp, "F-001", msg_prefix=termo)
        resp = self.client.get(reverse("familias:lista"), {"q": "inexistente"})
        self.assertNotContains(resp, "F-001")

    def test_detalhe(self):
        resp = self.client.get(reverse("familias:detalhe", args=[self.familia.pk]))
        self.assertContains(resp, "Maria Exemplo")
        self.assertContains(resp, "José Exemplo")
        self.assertContains(resp, "Criança Exemplo 0")


class SincronizacaoOfflineTestCase(BaseTestCase):
    def enviar(self, tipo, item_uuid, dados, client=None):
        return (client or self.client).post(
            reverse("sincronizar"), data=json.dumps({"tipo": tipo, "uuid": str(item_uuid), "dados": dados}),
            content_type="application/json",
        )

    def test_assentamento_e_familia_criados_offline(self):
        uuid_a, uuid_f = uuid.uuid4(), uuid.uuid4()
        r = self.enviar("assentamento", uuid_a, {"nome": "Ocupação Nova", "municipio": "Ponta Grossa", "status": "identificado"})
        self.assertEqual(r.status_code, 200, r.content)
        dados = dados_familia(Assentamento.objects.get(uuid=uuid_a), **componente(0))
        dados["comp-TOTAL_FORMS"] = "1"
        r = self.enviar("familia", uuid_f, dados)
        self.assertEqual(r.status_code, 200, r.content)
        familia = Familia.objects.get(uuid=uuid_f)
        self.assertEqual(familia.assentamento.uuid, uuid_a)
        self.assertEqual(familia.quantidade_moradores, 2)

    def test_reenvio_e_idempotente(self):
        item = uuid.uuid4()
        for _ in range(2):
            self.assertEqual(self.enviar("familia", item, dados_familia(self.assentamento)).status_code, 200)
        self.assertEqual(Familia.objects.count(), 1)
        self.assertEqual(Pessoa.objects.count(), 1)

    def test_erros_de_validacao_com_nomes_dos_campos(self):
        r = self.enviar("familia", uuid.uuid4(), dados_familia(self.assentamento, **{"resp-cpf": "123"}))
        self.assertEqual(r.status_code, 422)
        self.assertIn("resp-cpf", r.json()["erros"])

    def test_requisicao_invalida(self):
        r = self.client.post(reverse("sincronizar"), data="{nao é json", content_type="application/json")
        self.assertEqual(r.status_code, 400)
        r = self.enviar("outro_tipo", uuid.uuid4(), {})
        self.assertEqual(r.status_code, 400)

    def test_sem_login_retorna_401(self):
        self.client.logout()
        r = self.enviar("familia", uuid.uuid4(), dados_familia(self.assentamento))
        self.assertEqual(r.status_code, 401)
        self.assertFalse(Familia.objects.exists())

    def test_exige_csrf(self):
        cliente = Client(enforce_csrf_checks=True)
        cliente.force_login(User.objects.get(username="tecnico"))
        r = self.enviar("familia", uuid.uuid4(), dados_familia(self.assentamento), client=cliente)
        self.assertEqual(r.status_code, 403)


class AcessoTestCase(TestCase):
    def test_paginas_exigem_login(self):
        for url in [reverse("familias:lista"), reverse("familias:nova"), reverse("pendencias"), "/"]:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 302, url)

    def test_service_worker_na_raiz(self):
        resp = self.client.get("/sw.js")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Service-Worker-Allowed"], "/")


class RendaTestCase(BaseTestCase):
    """A renda é calculada no modelo, qualquer que seja a origem do dado."""

    def test_titular_soma_formal_e_informal_mesmo_fora_do_formulario(self):
        familia = Familia.objects.create(
            assentamento=self.assentamento, codigo_familiar="R-1", endereco="Rua", numero="1", bairro="B",
            tempo_residencia_imovel=1, tempo_residencia_municipio=1, celular="41999990000",
            declaracao_bens="nao_proprietario",
        )
        p = Pessoa.objects.create(
            familia=familia, papel=Pessoa.Papel.RESPONSAVEL, nome="X", genero="feminino", raca="parda",
            data_nascimento="1990-01-01", renda_formal=Decimal("100"), renda_informal=Decimal("50"),
            renda_total=Decimal("999"),  # valor errado vindo de fora é corrigido ao salvar
        )
        self.assertEqual(p.renda_total, Decimal("150"))

    def test_componente_sem_renda_vale_zero(self):
        dados = dados_familia(self.assentamento, **componente(0, **{"comp-0-renda_total": ""}))
        dados["comp-TOTAL_FORMS"] = "1"
        self.client.post(reverse("familias:nova"), dados)
        self.assertEqual(Familia.objects.get().componentes[0].renda_total, Decimal("0"))


class AutoriaTestCase(BaseTestCase):
    """Quem cadastrou e quem alterou ficam registrados (LGPD, art. 6º, X)."""

    def test_cadastro_e_edicao_registram_os_usuarios(self):
        self.client.post(reverse("familias:nova"), dados_familia(self.assentamento))
        familia = Familia.objects.get()
        tecnico = User.objects.get(username="tecnico")
        self.assertEqual((familia.criado_por, familia.atualizado_por), (tecnico, tecnico))

        outra = User.objects.create_user("outra_tecnica", password="senha-de-teste-123")
        self.client.force_login(outra)
        self.client.post(reverse("familias:editar", args=[familia.pk]), dados_familia(self.assentamento))
        familia.refresh_from_db()
        self.assertEqual((familia.criado_por, familia.atualizado_por), (tecnico, outra))

    def test_sincronizacao_offline_registra_o_usuario(self):
        self.client.post(
            reverse("sincronizar"), content_type="application/json",
            data=json.dumps({"tipo": "assentamento", "uuid": str(uuid.uuid4()),
                             "dados": {"nome": "A", "municipio": "B", "status": "identificado"}}),
        )
        self.assertEqual(Assentamento.objects.get(nome="A").criado_por.username, "tecnico")


class ConcorrenciaTestCase(BaseTestCase):
    """Uma cópia antiga (ex.: editada offline) não pode apagar alterações mais novas."""

    def setUp(self):
        super().setUp()
        self.client.post(reverse("familias:nova"), dados_familia(self.assentamento))
        self.familia = Familia.objects.get()
        # Versão que o técnico "A" tinha quando abriu a tela (e foi para campo sem internet).
        self.versao_antiga = self.client.get(
            reverse("familias:editar", args=[self.familia.pk])).context["form"].initial["versao"]
        # Enquanto isso, a técnica "B" corrige o celular online.
        outra = User.objects.create_user("tecnica_b", first_name="Beatriz", password="senha-de-teste-123")
        cliente_b = Client()
        cliente_b.force_login(outra)
        versao_b = cliente_b.get(reverse("familias:editar", args=[self.familia.pk])).context["form"].initial["versao"]
        cliente_b.post(reverse("familias:editar", args=[self.familia.pk]),
                       dados_familia(self.assentamento, celular="41988887777", versao=versao_b))

    def test_edicao_com_versao_antiga_e_recusada_pela_tela(self):
        resp = self.client.post(reverse("familias:editar", args=[self.familia.pk]),
                                dados_familia(self.assentamento, celular="41911112222", versao=self.versao_antiga))
        self.assertContains(resp, "alterado por Beatriz")
        self.familia.refresh_from_db()
        self.assertEqual(self.familia.celular, "41988887777")  # a correção de B foi preservada

    def test_edicao_offline_com_versao_antiga_e_recusada_na_sincronizacao(self):
        r = self.client.post(reverse("sincronizar"), content_type="application/json", data=json.dumps({
            "tipo": "familia", "uuid": str(self.familia.uuid),
            "dados": dados_familia(self.assentamento, celular="41911112222", versao=self.versao_antiga),
        }))
        self.assertEqual(r.status_code, 422)
        self.assertIn("alterado por Beatriz", " ".join(r.json()["erros"]["__all__"]))
        self.familia.refresh_from_db()
        self.assertEqual(self.familia.celular, "41988887777")

    def test_versao_atual_e_aceita(self):
        versao = self.client.get(reverse("familias:editar", args=[self.familia.pk])).context["form"].initial["versao"]
        resp = self.client.post(reverse("familias:editar", args=[self.familia.pk]),
                                dados_familia(self.assentamento, celular="41911112222", versao=versao))
        self.assertEqual(resp.status_code, 302)
