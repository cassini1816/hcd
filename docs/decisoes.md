# Registro de decisões

A especificação diz que "qualquer alteração de escopo, modelo de dados, arquitetura ou tecnologia deverá ser registrada e justificada". Este arquivo registra essas alterações.

---

## D1 — Coleta offline incluída no MVP

**Data:** 07/12/2026

**Especificação original:** a seção 3.1 deixa a sincronização offline fora do escopo, e a seção 17 a coloca como evolução futura.

**Decisão:** o MVP passa a incluir cadastro offline com sincronização posterior.

**Justificativa:** os assentamentos irregulares costumam ter pouca ou nenhuma cobertura de dados móveis, e é ali que o técnico está quando faz o cadastro. Sem o modo offline, o fluxo real seria preencher no papel e digitar depois, o que dobra o trabalho e aumenta os erros.

**Como foi feito:**
- Um *service worker* (`static/js/sw.js`) guarda as telas e os arquivos.
- `static/js/offline.js` coloca os cadastros numa fila (IndexedDB) e envia cada um a `POST /sincronizar/`.
- O servidor valida com **os mesmos formulários** das telas online (`familias/cadastro.py`). Nenhuma regra de negócio fica duplicada no navegador.
- Cada registro tem um `uuid` gerado no aparelho, o que torna o reenvio idempotente: enviar o mesmo item duas vezes não duplica o cadastro.
- Assentamentos são enviados antes das famílias, porque uma família pode depender de um assentamento criado offline.

**Impacto no modelo:** o campo `uuid` foi adicionado a Assentamento e Família.

**Concorrência (revisada na D5):** a versão inicial adotava *last write wins*. Na auto-revisão, isso foi trocado por controle de concorrência otimista.

**Limitações conhecidas:**
- O mapa de fundo só aparece sem internet nas áreas já vistas com conexão.
- O modo offline exige HTTPS ou `localhost`.

---

## D2 — Campos do Cadastro de Pretendentes da Cohapar

**Data:** 07/12/2026

**Especificação original:** a seção 2.2 previa uma família com poucos campos (código, responsável, quantidade de moradores, renda e situação ocupacional). A seção 3.1 excluía o cadastro individual dos moradores, e a seção 10 pedia coleta mínima, sem CPF de todos os moradores.

**Decisão:** o cadastro de família reproduz os campos do *Cadastro de Pretendentes* da Cohapar (sistema `pretendentesOnline`), conferidos nas telas do sistema em 07/12/2026:

| Etapa Cohapar | Onde fica no MVP |
|---|---|
| 1. Informações do responsável familiar | `Pessoa(papel=responsavel)`, mais o endereço e o contato em `Familia` |
| 2. Informações do cônjuge | `Pessoa(papel=conjuge)`, opcional |
| 3. Composição familiar | `Pessoa(papel=componente)`, de 0 a N |
| 4. Condições de moradia e declaração de bens | campos de moradia e benefícios em `Familia` |

**Justificativa:** com os mesmos dados do sistema oficial, o levantamento em campo pode alimentar o cadastro habitacional sem que a família tenha de ser entrevistada de novo.

**O que ficou de fora, e por quê:**
- *Senha, confirmação de senha e captcha:* pertencem ao autoatendimento do cidadão. Aqui quem acessa é o técnico autenticado.
- *Confirmação de e-mail:* serve para evitar erro de digitação no autoatendimento e é desnecessária com o técnico.
- *Escolha de empreendimento:* depende da oferta de cada município e é uma decisão da família no portal, não do levantamento.
- *Cidade:* vem do município do assentamento.

**Adaptações:**
- `quantidade_moradores` e `renda_familiar` agora são **calculados**: moradores são todas as pessoas cadastradas, e a renda familiar é a do titular mais a do cônjuge, como na tela da Cohapar.
- O campo `situacao_ocupacional` da família foi substituído pela situação da renda formal e informal de cada pessoa, como na Cohapar.
- DDD e número viraram um único campo de telefone, validado com 10 ou 11 dígitos.

**[CONFERIR] Listas de opções:** as telas mostram os rótulos, mas não o conteúdo de todas as listas suspensas, como gênero, escolaridade, estado civil, situação da propriedade, tipo de construção, energia e água. Elas foram montadas a partir de padrões públicos (IBGE e CadÚnico), estão em `familias/opcoes.py` e precisam ser conferidas com o sistema da Cohapar.

**Impacto LGPD:** o cadastro passa a ter dados pessoais de todos os moradores e **dados sensíveis**: raça/cor e deficiência (art. 5º, II). Antes de qualquer uso com dados reais, é preciso:
1. definir com a Cohapar a base legal (provavelmente execução de políticas públicas, arts. 7º, III e 11, II, b);
2. definir perfis de acesso (hoje qualquer técnico autenticado vê todas as famílias);
3. definir a retenção e o descarte, inclusive dos dados que ficam nos aparelhos;
4. elaborar o relatório de impacto (RIPD), se a Cohapar entender necessário.

**Medidas já implementadas:**
- autenticação obrigatória;
- proteção CSRF, inclusive na sincronização;
- escape de conteúdo;
- `.env` fora do repositório;
- limpeza das páginas guardadas ao sair;
- somente dados fictícios nos testes e no comando `popular_demo`.

---

## D3 — Valores de "situação" do assentamento

Os valores de status, conforme a seção 2.1, que pede valores "simples e documentados":

| Valor | Significado |
|---|---|
| `identificado` | área conhecida, cadastramento ainda não iniciado |
| `em_cadastramento` | equipe em campo cadastrando famílias |
| `cadastrado` | cadastramento das famílias concluído |
| `em_intervencao` | área com intervenção habitacional ou social em andamento |

---

## D4 — Riscos aceitos no MVP (auto-revisão)

Itens identificados na auto-revisão que **não** foram corrigidos, com justificativa:

| Risco | Por que não agora | Mitigação atual | Caminho futuro |
|---|---|---|---|
| Os cadastros pendentes ficam **sem criptografia** no IndexedDB do aparelho. | Criptografar exige uma chave. Guardada no próprio aparelho, ela não protege contra quem tem o aparelho; derivada da senha, exige pedir a senha offline e pode gerar perda de dados se a senha for esquecida. É uma decisão de produto, não só técnica. | Ao sair, as páginas guardadas são apagadas. A fila só existe até a sincronização, e o aparelho deve ter bloqueio de tela (orientação à equipe). | Aparelhos institucionais com MDM e criptografia de disco, ou criptografia com chave derivada da senha (Web Crypto). |
| Qualquer técnico autenticado vê e edita todas as famílias. | Os perfis de acesso dependem da política da Cohapar (seção 10 da especificação: "deverá ser definida antes da utilização de dados reais"). | Autenticação obrigatória e autoria registrada em cada alteração (D5). | Perfis por município ou equipe e permissões do Django por grupo. |
| Um conflito de edição só é **detectado**: não há tela para comparar e mesclar as versões. | A tela de mesclagem é cara para um MVP, e o conflito é raro. | Nada é gravado e a mensagem diz quem alterou e quando. A pessoa revisa e refaz a alteração. | Tela de comparação lado a lado. |
| A lista de páginas guardadas para uso offline está escrita à mão em `sw.js`. | O service worker é um arquivo estático e não passa pelo template do Django. | O comentário no arquivo indica o que atualizar. | Gerar a lista no servidor (view que serve o `sw.js` com as rotas). |

---

## D5 — Mudanças da auto-revisão

| Área | Mudança |
|---|---|
| Arquitetura | Controle de concorrência otimista (`config/concorrencia.py`): uma edição feita sobre uma versão antiga é recusada, em vez de apagar as alterações mais novas. |
| Arquitetura | A sincronização de cada entidade saiu de `config/views.py` e foi para o próprio app (`*/sincronizacao.py`). |
| Segurança / LGPD | Autoria: `criado_por`, `atualizado_por` e `data_atualizacao` (`config/auditoria.py`). |
| Segurança | Limite de tentativas de login (`config/login.py`). |
| Refatoração | Regra única de renda em `Pessoa.calcular_renda_total()`. |
| Legibilidade | Rotas pelo Django em vez de URLs escritas à mão, estado explícito em `CadastroFamilia` e remoção de código morto. |

---

## D6 — Correções pós-revisão

| Item | Situação |
|---|---|
| Versão por data dependia do relógio e tinha uma janela entre a checagem e a gravação | **Corrigido:** a versão agora é um contador, gravado com `UPDATE ... WHERE versao = <lida>`. |
| A lista offline do `sw.js` era escrita à mão (e faltava o `cadastro.js`) | **Corrigido:** o servidor gera a lista e a versão do cache vem de um hash do conteúdo. |
| O limite de login usava a memória do processo | **Corrigido:** usa `DatabaseCache`, compartilhado entre processos. |
| Cobertura de testes não era medida | **Corrigido:** `coverage` com cobertura de ramificações (ver README). |
