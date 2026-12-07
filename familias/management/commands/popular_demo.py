"""
Cria dados FICTÍCIOS para demonstração e validação do protótipo.

    python manage.py popular_demo

Nomes, CPFs e endereços são inventados; os CPFs são gerados apenas para
passar na validação de dígitos. Não usar dados reais de famílias (seção 10).
"""
import random
from datetime import date, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from assentamentos.models import Assentamento
from familias.models import Familia, Pessoa

ASSENTAMENTOS = [
    ("Vila Esperança (fictícia)", "Curitiba", -25.5163, -49.2913, "em_cadastramento"),
    ("Jardim das Flores (fictício)", "Londrina", -23.3426, -51.1820, "identificado"),
    ("Ocupação Beira Rio (fictícia)", "Ponta Grossa", -25.1027, -50.1438, "cadastrado"),
    ("Vila Nova Aurora (fictícia)", "Maringá", -23.4378, -51.9563, "identificado"),
    ("Recanto do Sol (fictício)", "Cascavel", None, None, "identificado"),
]
NOMES = ["Ana", "Bruno", "Carla", "Diego", "Elisa", "Fábio", "Gabriela", "Hugo", "Iara", "João",
         "Karina", "Luís", "Marta", "Nelson", "Olívia", "Paulo", "Rita", "Sérgio", "Tânia", "Vítor"]
SOBRENOMES = ["Exemplo", "Ficticio", "Teste", "Demonstracao", "Modelo", "Amostra"]


def cpf_ficticio(rng):
    d = [rng.randint(0, 9) for _ in range(9)]
    for pos in (9, 10):
        d.append((sum(d[i] * (pos + 1 - i) for i in range(pos)) * 10) % 11 % 10)
    return "".join(map(str, d))


class Command(BaseCommand):
    help = "Cria assentamentos e famílias fictícios para demonstração."

    def add_arguments(self, parser):
        parser.add_argument("--familias", type=int, default=4, help="Famílias por assentamento (padrão 4).")

    @transaction.atomic
    def handle(self, *args, **opts):
        rng = random.Random(42)
        criadas = 0
        for nome, municipio, lat, lng, status in ASSENTAMENTOS:
            a, _ = Assentamento.objects.get_or_create(
                nome=nome, municipio=municipio,
                defaults={"latitude": lat, "longitude": lng, "status": status,
                          "descricao": "Registro fictício para demonstração."},
            )
            for _ in range(opts["familias"]):
                criadas += 1
                codigo = f"DEMO-{criadas:04d}"
                if Familia.objects.filter(codigo_familiar=codigo).exists():
                    continue
                f = Familia.objects.create(
                    assentamento=a, codigo_familiar=codigo,
                    endereco=f"Rua Fictícia {rng.randint(1, 30)}", numero=str(rng.randint(1, 500)),
                    bairro=a.nome, tempo_residencia_imovel=rng.randint(0, 15),
                    tempo_residencia_municipio=rng.randint(1, 30), celular="41900000000",
                    situacao_propriedade=rng.choice(["ocupacao", "cedida", "alugada"]),
                    tipo_construcao=rng.choice(["madeira", "mista", "aproveitado", "alvenaria"]),
                    area_risco=rng.random() < 0.3, declaracao_bens="nao_proprietario",
                    recebe_bolsa_familia=(bf := rng.random() < 0.5),
                    valor_bolsa_familia=Decimal("600") if bf else None,
                )
                if f.situacao_propriedade == "alugada":
                    f.valor_aluguel = Decimal(rng.randint(200, 600))
                    f.save()
                Pessoa.objects.create(
                    familia=f, papel=Pessoa.Papel.RESPONSAVEL, cpf=cpf_ficticio(rng),
                    nome=f"{rng.choice(NOMES)} {rng.choice(SOBRENOMES)}", nome_mae="Mãe Fictícia",
                    genero=rng.choice(["feminino", "masculino"]), raca=rng.choice(["parda", "preta", "branca"]),
                    data_nascimento=date(1970, 1, 1) + timedelta(days=rng.randint(0, 12000)),
                    deficiencias=["nao"], escolaridade="fund_inc", estado_civil="solteiro",
                    renda_informal=Decimal(rng.randint(0, 1800)), renda_total=Decimal("0"),
                )
                for i in range(rng.randint(0, 4)):
                    Pessoa.objects.create(
                        familia=f, papel=Pessoa.Papel.COMPONENTE, nome=f"{rng.choice(NOMES)} {rng.choice(SOBRENOMES)}",
                        parentesco="filho", genero=rng.choice(["feminino", "masculino"]), raca="parda",
                        data_nascimento=date(2008, 1, 1) + timedelta(days=rng.randint(0, 5000)),
                        deficiencias=["nao"],
                    )
                resp = f.responsavel
                resp.renda_total = resp.renda_informal
                resp.save()
                f.atualizar_totais()
        self.stdout.write(self.style.SUCCESS(
            f"Pronto: {Assentamento.objects.count()} assentamentos e {Familia.objects.count()} famílias (fictícios)."))
