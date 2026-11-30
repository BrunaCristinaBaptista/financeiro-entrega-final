# Sistema de Gestão Financeira Pessoal (POO II)

## Entrega Final — Eventos, interface e padrão bônus (DATA_DA_ENTREGA)

Esta é a entrega final: o sistema inteiro, do domínio ao ponto de entrada. O que entrou nesta etapa:

- **Eventos de domínio:** `LancamentoRegistrado`, `LancamentoReclassificado` e `ExtratoConciliado` são fatos imutáveis, com nome no passado. Os casos de uso só **anunciam** o fato, depois de guardar, por um **barramento** (`BarramentoEventos`, porta da aplicação; `BarramentoEmMemoria`, adaptador da infraestrutura).
- **Dois manipuladores independentes:** `RegistrarAuditoria` (uma linha na trilha para cada fato, **guardada no SQLite**) e `AlertarOrcamentoEstourado` (avisa quando uma despesa faz uma categoria passar do limite do mês). Quem reage a quê é decidido num lugar só, a raiz de composição.
- **Reação que falha é isolada e registrada:** se o alerta falhar, a despesa continua guardada, quem a registrou não recebe erro, e a falha fica na auditoria e no log.
- **Atomicidade:** registrar um lançamento grava o lançamento **e** o novo saldo numa **transação só** (`TransacaoSQLite`). Na entrega 4 eram duas gravações separadas; isso era uma limitação conhecida e foi resolvido.
- **Padrão bônus, Chain of Responsibility:** os movimentos que só estavam no extrato deixaram de entrar todos como "A Classificar". Uma corrente de regras (o que você já decidiu antes → palavras-chave → "A Classificar") escolhe a categoria.
- **Camada de entrada:** `financeiro/entrada/` com um **cenário fixo** e um **menu de terminal**. O `main.py` escolhe entre os dois, e nenhum deles conhece a infraestrutura.

```
financeiro/
├── composicao.py          # raiz de composição: monta tudo, inscreve os manipuladores, monta a corrente
├── dominio/               # o que o negócio é: entidades, regras, estratégias, eventos, orçamento, classificação
├── aplicacao/             # o que o sistema faz: casos de uso, manipuladores, portas, relatório
│   └── casos_de_uso/
├── infraestrutura/        # como fala com o mundo: arquivos, SQLite, barramento, auditoria, terminal
└── entrada/               # quem usa o sistema: cenários com dados fixos e menu de terminal
main.py                    # o arquivo que se executa: lê os argumentos e chama a entrada
```

### Como executar

A pasta `dados/` tem extratos de exemplo (fictícios) de outubro/2026: Nubank em CSV e JSON, e Banco do Brasil em OFX.

```bash
python main.py                              # cenário de outubro/2026, SQLite em financeiro.db, relatório em saida/
python main.py                              # de novo: os dados e a auditoria já estão no banco
python main.py --lancar-pendencias          # lança o que só estava no extrato, já classificado pela corrente
python main.py --cenario falha-no-alerta    # uma reação que falha (roda num banco em memória)
python main.py menu                         # menu de terminal, sobre o mesmo financeiro.db
python main.py --armazenamento memoria      # nada é guardado: toda execução começa do zero
python main.py --help                       # todas as opções
```

Na primeira execução: o alerta de orçamento dispara (a conta de luz faz a Moradia passar de R$ 1.400,00), o saldo fica em R$ 3.844,80, **6 movimentos são conciliados**, **3 estão no extrato e não foram lançados** (farmácia, pagamento de fatura e tarifa) e **1 foi lançado e não está no banco** (uma venda ainda não paga). No fim aparece a trilha de auditoria. Na segunda execução nada é cadastrado de novo, o alerta não se repete e a trilha continua lá. Com `--lancar-pendencias`, os 3 movimentos entram já classificados (Saúde, Cartão de Crédito e Tarifas Bancárias). Para começar do zero, apague o arquivo `financeiro.db`.

**Mapeamento Semântico dos Relacionamentos**

- **Composição (`Estabelecimento` ◆→ `Endereco`):** O ciclo de vida do `Endereco` está contido no `Estabelecimento`. Se o estabelecimento for removido, o endereço deixa de existir.
- **Composição (`Cartao` ◆→ `Fatura`):** As faturas são criadas pelo próprio cartão e só existem dentro dele.
- **Agregação (`Lancamento` ◇→ `Conta`):** O lançamento referencia uma conta de origem, que existe no sistema antes e depois do lançamento.
- **Agregação (`Despesa` ◇→ `FormaPagamento`):** A despesa guarda a estratégia de pagamento e delega a ela o efeito no dinheiro (`processar`).
- **Agregação (`Investimento` ◇→ `EstrategiaRendimento`):** O investimento guarda a regra de rendimento combinada na aplicação.
- **Agregação (`RendimentoTaxaFixa` ◇→ `EstrategiaJuros`):** Poupança e pré-fixado reaproveitam o cálculo de juros por composição.
- **Agregação (`Fechamento` ◇→ `Lancamento`):** O fechamento reúne múltiplos lançamentos do período para consolidar balanços.
- **Associação (`CartaoCredito` → `Cartao` → `ContaBancaria`):** A compra no crédito aponta para o cartão, que aponta para a conta que paga a fatura.
- **Dependência (`FormaPagamento` ⇢ `Conta`):** A estratégia de pagamento recebe a `Conta` em `validar_conta(conta)` e `processar(...)`, sem reter referência.
- **Dependência (`ContaRecorrente` ⇢ `EstrategiaJuros`, `Investimento` ⇢ `CorrecaoMonetaria`):** Recebem a estratégia por parâmetro, apenas no momento do cálculo.
- **Dependência (casos de uso ⇢ `RepositorioConta`, `RepositorioLancamento`, `FabricaLeitor`, `FabricaImportador`, `Exportador`):** Cada caso de uso recebe pelo construtor só os contratos que usa.
- **Agregação (`RepositorioLancamentoSQLite` ◇→ `RepositorioConta`):** O repositório de lançamentos recebe o de contas para reconstituir a conta de cada lançamento.
- **Realização (repositórios em memória e SQLite ⇢ contratos do domínio; leitores, importadores e fábricas ⇢ portas da aplicação):** A infraestrutura implementa abstrações que pertencem a quem as usa.
- **Dependência (`CriadorLeitor` ⇢ `Leitor`, `CriadorImportador` ⇢ `Importador`, `ExportadorX` ⇢ `DocumentoX`):** As factories só criam e devolvem o objeto; não guardam referência a ele.
- **Dependência (casos de uso ⇢ `BarramentoEventos`, `Transacao`):** Os casos de uso de registro recebem o barramento para anunciar o fato e a transação para gravar tudo junto.
- **Dependência (casos de uso ⇢ eventos):** O caso de uso cria o evento (`LancamentoRegistrado.de(lancamento)`) e o entrega ao barramento; não guarda referência.
- **Agregação (`BarramentoEmMemoria` ◇→ manipuladores):** O barramento guarda, por tipo de evento, a lista de quem se inscreveu. Os manipuladores existem fora dele e são inscritos pela raiz de composição.
- **Agregação (`RegistrarAuditoria` ◇→ `RegistroAuditoria`; `AlertarOrcamentoEstourado` ◇→ `Notificador`, `Orcamento`, `RepositorioLancamento`):** Cada manipulador recebe pelo construtor só o que usa.
- **Associação reflexiva (`RegraDeClassificacao` → `RegraDeClassificacao`, 0..1):** Cada elo da corrente guarda o próximo.
- **Agregação (`PorHistorico` ◇→ `RepositorioLancamento`; `LancarPendenciasDoExtrato` ◇→ `RegraDeClassificacao`):** O elo do histórico consulta o que já está guardado; o caso de uso recebe só o primeiro elo.
- **Dependência (`Menu`, cenários ⇢ `Aplicacao`):** A entrada recebe o sistema montado e só chama os casos de uso.
- **Agregação (`ConciliadorBancario` ◇→ `ItemExtrato`, `MovimentoBancario`):** O conciliador recebe os itens do extrato e os movimentos do sistema para confrontá-los.
- **Composição (`ResultadoConciliacao` ◆→ `ParConciliado`):** Os pares conciliados só existem dentro do resultado.
- **Realização (`Lancamento`, `Fatura` ⇢ `MovimentoBancario`):** Os dois cumprem o mesmo contrato (`valor`, `sinal`, `data_movimento_bancario`, `descricao`) sem herdar de uma classe em comum.
- **Generalização / Herança (△):**
    - `Conta` ← `CarteiraFisica`, `ContaBancaria`
    - `FormaPagamento` ← `Dinheiro`, `Pix`, `CartaoDebito`, `Transferencia`, `CartaoCredito`
    - `Lancamento` ← `Receita`, `Despesa`, `Investimento`
    - `Despesa` ← `GastoFixo`, `ContaRecorrente`
    - `EstrategiaJuros` ← `JurosSimples`, `JurosCompostos`
    - `EstrategiaRendimento` ← `SemRendimento`, `RendimentoTaxaFixa` (← `RendimentoPoupanca`, `RendimentoPrefixado`), `RendimentoPosfixado`
    - `CorrecaoMonetaria` ← `CorrecaoIndiceAcumulado`, `CorrecaoSelic`
    - `Leitor` ← `LeitorCSV`, `LeitorJSON`, `LeitorOFX`
    - `Importador` ← `ImportadorPorCampos` (← `ImportadorNubank`, `ImportadorBancoDoBrasil`)
    - `RepositorioConta` ← `RepositorioContaMemoria`, `RepositorioContaSQLite`
    - `RepositorioLancamento` ← `RepositorioLancamentoMemoria`, `RepositorioLancamentoSQLite`
    - `ExportadorRelatorio` ← `ExportadorCSV`, `ExportadorHTML`, `ExportadorMarkdown`
    - `Documento` ← `DocumentoCSV`, `DocumentoHTML`, `DocumentoMarkdown`
    - `BarramentoEventos` ← `BarramentoEmMemoria`
    - `RegistroAuditoria` ← `RegistroAuditoriaMemoria`, `RegistroAuditoriaSQLite`
    - `Notificador` ← `NotificadorTerminal`, `CanalDeAlertasForaDoAr` (simulação do cenário de falha)
    - `Transacao` ← `TransacaoMemoria`, `TransacaoSQLite`
    - `RegraDeClassificacao` ← `PorHistorico`, `PorPalavraChave`, `CategoriaProvisoria`

### Diagramas de classes

O sistema está dividido em diagramas pequenos, um por assunto, para caberem na tela e na impressão. Os quatro primeiros são os novos (ou refeitos) desta entrega. Cada área tem uma cor, e uma classe com **borda tracejada** é detalhada em outro diagrama (aparece só para mostrar a ligação). Os números em vermelho são a **multiplicidade**: `1` (exatamente um), `0..1` (um ou nenhum), `*` (vários).

<p align="center"><img src="docs/diagramas/0_legenda.svg" alt="Legenda dos tipos de relacionamento" width="484"></p>

#### 14. Quatro camadas e a regra de dependência

A visão geral: as dependências apontam para dentro. O domínio não conhece ninguém; a aplicação conhece o domínio; a infraestrutura implementa os contratos das duas. A entrada chama os casos de uso e recebe o sistema montado da raiz de composição, sem conhecer a infraestrutura.

<p align="center"><img src="docs/diagramas/14_camadas.svg" alt="14. Quatro camadas e a regra de dependência" width="460"></p>

#### 15. Eventos e barramento

Os casos de uso criam o fato e o entregam ao barramento. Eles não sabem quem vai reagir.

<p align="center"><img src="docs/diagramas/15_eventos.svg" alt="15. Eventos e barramento" width="590"></p>

#### 16. Manipuladores

Cada reação é um manipulador pequeno, que recebe pelo construtor só as portas que usa.

<p align="center"><img src="docs/diagramas/16_manipuladores.svg" alt="16. Manipuladores" width="640"></p>

#### 17. Classificação do extrato (Chain of Responsibility)

O padrão bônus. Cada elo tenta classificar e, se não souber, passa ao próximo; o último sempre decide.

<p align="center"><img src="docs/diagramas/17_classificacao.svg" alt="17. Classificação do extrato (Chain of Responsibility)" width="640"></p>

#### 12. Repositórios

Contratos no domínio, duas implementações na infraestrutura. O repositório de lançamentos em SQLite recebe o de contas para reconstituir a conta de cada lançamento.

<p align="center"><img src="docs/diagramas/12_repositorios.svg" alt="12. Repositórios" width="640"></p>

#### 13. Casos de uso e seus colaboradores

Cada caso de uso depende só de contratos (repositórios do domínio e portas da aplicação), nunca de classes concretas.

<p align="center"><img src="docs/diagramas/13_casos_de_uso.svg" alt="13. Casos de uso e seus colaboradores" width="640"></p>

#### 1. Contas, cartão e fatura

Hierarquia de contas e o cartão de crédito com suas faturas.

<p align="center"><img src="docs/diagramas/1_contas_cartao.svg" alt="1. Contas, cartão e fatura" width="569"></p>

#### 2. Formas de pagamento (Strategy)

Dinheiro, Pix, débito e transferência usam o comportamento padrão (débito imediato) e mudam só a validação da conta; o `CartaoCredito` sobrescreve `processar` e manda a compra para a fatura.

<p align="center"><img src="docs/diagramas/2_formas_pagamento.svg" alt="2. Formas de pagamento (Strategy)" width="640"></p>

#### 3. Lançamentos

Hierarquia de lançamentos. A `Despesa` guarda a forma de pagamento e o `Investimento` guarda a estratégia de rendimento.

<p align="center"><img src="docs/diagramas/3_lancamentos.svg" alt="3. Lançamentos" width="640"></p>

#### 4. Cadastros

Categoria, estabelecimento e endereço.

<p align="center"><img src="docs/diagramas/4_cadastros.svg" alt="4. Cadastros" width="631"></p>

#### 5. Rendimento (Strategy)

Guardado como atributo do `Investimento`. Poupança e pré-fixado reaproveitam os juros por composição.

<p align="center"><img src="docs/diagramas/5_rendimento.svg" alt="5. Rendimento (Strategy)" width="640"></p>

#### 6. Juros (Strategy)

Recebido por parâmetro em `ContaRecorrente.calcular_juros_atraso()` e reaproveitado pelo rendimento de taxa fixa.

<p align="center"><img src="docs/diagramas/6_juros.svg" alt="6. Juros (Strategy)" width="384"></p>

#### 7. Correção monetária (Strategy)

Recebida por parâmetro em `Investimento.ganho_real()`. IPCA e INPC são instâncias de `CorrecaoIndiceAcumulado`, não classes.

<p align="center"><img src="docs/diagramas/7_correcao_monetaria.svg" alt="7. Correção monetária (Strategy)" width="456"></p>

#### 8. Fechamento, conciliação e relatório

A conciliação confronta o extrato com qualquer `MovimentoBancario` (lançamentos e faturas pagas) e devolve um `ResultadoConciliacao` com as pendências dos dois lados.

<p align="center"><img src="docs/diagramas/8_consolidacao.svg" alt="8. Fechamento, conciliação e relatório" width="640"></p>

#### 9. Leitores de extrato (Simple Factory)

Os contratos `Leitor` e `FabricaLeitor` são da aplicação; o `CriadorLeitor` e os leitores concretos, da infraestrutura.

<p align="center"><img src="docs/diagramas/9_leitores.svg" alt="9. Leitores de extrato (Simple Factory)" width="623"></p>

#### 10. Importadores por banco (Simple Factory)

Os contratos `Importador` e `FabricaImportador` são da aplicação; a base com o método-molde e os importadores concretos, da infraestrutura.

<p align="center"><img src="docs/diagramas/10_importadores.svg" alt="10. Importadores por banco (Simple Factory)" width="640"></p>

#### 11. Exportação do relatório (Factory Method)

Cada exportador concreto decide qual documento criar (`criar_documento()`); o roteiro do relatório (`gerar()`) é o mesmo para todos.

<p align="center"><img src="docs/diagramas/11_exportacao.svg" alt="11. Exportação do relatório (Factory Method)" width="640"></p>

> Os diagramas são gerados por `docs/diagramas/gerar.py` com o [Graphviz](https://graphviz.org/). Para alterar um diagrama, edite o script e rode `python docs/diagramas/gerar.py docs/diagramas` (é preciso ter o Graphviz instalado).

## 1. Primeiros Passos e Ambiente

```bash
mkdir -p financeiro tests
python3 -m venv .venv
source .venv/bin/activate
pip install pytest
pip freeze > requirements.txt
touch financeiro/__init__.py tests/__init__.py
mkdir -p financeiro/dominio financeiro/aplicacao/casos_de_uso financeiro/infraestrutura financeiro/entrada dados
mkdir -p tests/dominio tests/aplicacao tests/infraestrutura tests/entrada
touch financeiro/{dominio,aplicacao,aplicacao/casos_de_uso,infraestrutura,entrada}/__init__.py
touch tests/{dominio,aplicacao,infraestrutura,entrada}/__init__.py
```

Os testes seguem as mesmas pastas das camadas (`tests/dominio`, `tests/aplicacao`, `tests/infraestrutura`, `tests/entrada`). O `tests/conftest.py` limpa o cadastro de categorias antes de cada teste.

## 2. Módulo Categoria

### Regras de Negócio de Categoria

1. **Identificação obrigatória:** Toda categoria exige um nome preenchido. Textos vazios ou formados apenas por espaços em branco disparam `ValueError`.
2. **Sanitização de bordas:** Espaços residuais no início e no final de `nome` e `descricao` são removidos via `.strip()`.
3. **Descrição facultativa:** O campo `descricao` é opcional; quando não informado, assume `None`.
4. **Normalização sem acentos e caixa baixa (Anti-duplicação):** Variações gráficas de acento (como `"Alimentação"` e `"alimentacao"`) e maiúsculas/minúsculas são tratadas como o mesmo nome via normalização Unicode NFKD.
5. **Criação estrita (`criar`):** Método de cadastro manual que levanta `ValueError` se o nome já estiver registrado no sistema.
6. **Criação tolerante/idempotente (`criar_ou_obter`):** Retorna a instância já existente caso o nome coincida, ou cadastra uma nova caso ainda não exista.

**Arquivo:** [`financeiro/dominio/categoria.py`](financeiro/dominio/categoria.py)

### Descrições dos Testes Unitários de Categoria

- `test_cria_categoria_com_nome`: Garante que a instanciação direta via `__init__` atribui o nome correto ao atributo `nome`.
- `test_criar_categoria_com_sucesso_apenas_nome`: Verifica se o campo `descricao` fica como `None` quando omitido.
- `test_criar_categoria_com_nome_e_descricao`: Garante o armazenamento conjunto de nome e descrição customizada.
- `test_erro_ao_criar_categoria_com_nome_vazio`: Valida que nomes compostos apenas por espaços disparam `ValueError`.
- `test_impede_duplicacao_com_mesmo_nome_ou_acentos`: Valida a regra restrita do método `criar`, garantindo erro ao tentar cadastrar categorias com o mesmo nome ou variações com/sem acento.
- `test_criar_ou_obter_reaproveita_instancia`: Garante que o método `criar_ou_obter` reaproveita a mesma referência em memória ao receber grafias equivalentes, mantendo o nome original.

**Arquivo:** [`tests/dominio/test_categoria.py`](tests/dominio/test_categoria.py)

## 3. Módulo Endereco

### Regras de Negócio de Endereco

1. **Campos estruturais obrigatórios:** O endereço exige `logradouro`, `numero`, `bairro`, `cidade` e `estado`. Nenhum deles pode ser nulo, vazio ou conter apenas espaços em branco; caso contrário, dispara `ValueError`.
2. **Higienização de bordas:** Espaços em branco sobressalentes nas pontas de todas as strings são removidos via `.strip()`.
3. **Normalização de UF:** A sigla do estado é padronizada automaticamente em letras maiúsculas (ex: `"sp"` vira `"SP"`).
4. **Campos opcionais:** `complemento` e `cep` são facultativos. Se omitidos ou passados vazios, seus valores devem ser `None`.
5. **Sanitização e validação de CEP:** Se o CEP for informado, remove-se qualquer caractere não numérico (como pontos e traços). O resultado final deve ter exatamente 8 dígitos numéricos; caso contrário, dispara `ValueError`.
6. **Apresentação visual (`@property`):**
    - `cep_formatado`: Retorna o CEP na máscara `XXXXX-XXX` (ou `None` se ausente).
    - `formatado`: Retorna o endereço concatenado de forma legível (`Logradouro, Nº[, Complemento] - Bairro, Cidade/UF[ - CEP: XXXXX-XXX]`).

**Arquivo:** [`financeiro/dominio/endereco.py`](financeiro/dominio/endereco.py)

### Descrições dos Testes Unitários de Endereco

- `test_cria_endereco_valido_minimo`: Garante que o construtor aceita os 5 campos obrigatórios com complemento e cep em `None`, gerando o texto base correto em `formatado`.
- `test_cria_endereco_completo_com_mascara_cep`: Garante a sanitização do CEP (retirando o hífen), a geração de `cep_formatado` e a composição de todos os dados (incluindo complemento) em `formatado`.
- `test_converte_estado_para_maiusculo`: Valida a regra de formatação automática da sigla da UF para maiúsculas (ex: `"pr"` $\rightarrow$ `"PR"`).
- `test_erro_cep_com_tamanho_invalido`: Garante que CEPs com mais ou menos de 8 dígitos disparam `ValueError`.
- `test_erro_campos_obrigatorios_vazios`: Usa parametrização para testar isoladamente que deixar qualquer um dos campos obrigatórios em branco dispara `ValueError`.

**Arquivo:** [`tests/dominio/test_endereco.py`](tests/dominio/test_endereco.py)

## 4. Módulo Estabelecimento

### Regras de Negócio de Estabelecimento

1. **Identificação obrigatória:** Todo estabelecimento precisa de um `nome` preenchido. Textos vazios ou compostos apenas por espaços disparam `ValueError`.
2. **Higienização de bordas:** Espaços em branco extras no início e no final de `nome` são removidos com `.strip()`.
3. **Associação opcional com Categoria:** O estabelecimento pode receber uma `categoria_padrao` (instância de `Categoria`), usada como sugestão inicial para lançamentos. Se omitida, assume `None`.
4. **Sanitização e validação de CNPJ:** O campo `cnpj` é opcional. Se informado, caracteres não numéricos são removidos e a string deve conter exatamente 14 dígitos; caso contrário, dispara `ValueError`.
5. **Sanitização e validação de Telefone:** O campo `telefone` é opcional. Se informado, caracteres não numéricos são removidos e a string deve conter 10 dígitos (telefone fixo) ou 11 dígitos (celular), ambos com DDD; caso contrário, dispara `ValueError`.
6. **Composição com Endereço:** O estabelecimento instancia internamente um objeto `Endereco` se os 5 campos essenciais (`logradouro`, `numero`, `bairro`, `cidade`, `estado`) forem fornecidos. Caso nenhum campo de endereço seja informado, `self.endereco` permanece `None`. Se dados parciais forem passados, dispara `ValueError`.
7. **Propriedades formatadas (`@property`):**
    - `cnpj_formatado`: Retorna no formato `XX.XXX.XXX/XXXX-XX` (ou `None`).
    - `telefone_formatado`: Retorna no formato `(XX) XXXX-XXXX` ou `(XX) XXXXX-XXXX` (ou `None`).
    - `endereco_formatado`: Delega a apresentação à propriedade `formatado` do objeto `Endereco` interno (ou `None`).

**Arquivo:** [`financeiro/dominio/estabelecimento.py`](financeiro/dominio/estabelecimento.py)

### Descrições dos Testes Unitários de Estabelecimento

- `test_cria_estabelecimento_apenas_com_nome`: Confirma o cadastro com a informação mínima obrigatória, mantendo opcionais e endereço em `None`.
- `test_cria_estabelecimento_com_categoria_padrao`: Valida a associação correta com uma instância de `Categoria`.
- `test_sanitizacao_e_mascara_cnpj`: Valida que o CNPJ perde pontos e traços na sanitização e expõe a máscara padrão `XX.XXX.XXX/XXXX-XX`.
- `test_erro_ao_informar_cnpj_invalido`: Garante que CNPJs com tamanho diferente de 14 dígitos disparam `ValueError`.
- `test_sanitizacao_e_mascara_telefone_celular_e_fixo`: Valida que números com 10 ou 11 dígitos são aceitos e formatados conforme o padrão de fixo ou celular com DDD.
- `test_erro_ao_informar_telefone_invalido`: Garante que telefones fora do padrão de 10 ou 11 dígitos disparam `ValueError`.
- `test_composicao_endereco_completo`: Garante que o estabelecimento monta internamente a entidade `Endereco` e repassa a formatação pela property `endereco_formatado`.
- `test_erro_ao_passar_endereco_incompleto`: Garante que passar apenas parte dos dados obrigatórios de endereço dispara `ValueError`, evitando endereços inconsistentes.
- `test_erro_ao_criar_sem_nome`: Valida a recusa de nomes vazios ou preenchidos apenas com espaços.

**Arquivo:** [`tests/dominio/test_estabelecimento.py`](tests/dominio/test_estabelecimento.py)

## 5. Módulo Conta

### Regras de Negócio de Conta

1. **Identificação obrigatória:** Toda conta exige um nome não vazio.
2. **Saldo inicial monetário:** O `saldo_inicial` é opcional, com padrão 0, e é guardado como `Decimal`.
3. **Movimentações (`creditar` e `debitar`):**
    - Valores devem ser estritamente positivos (`> 0`).
    - `debitar` não permite saldo final negativo (dispara `ValueError`).
4. **Transferência (`transferir(valor, destino)`):**
    - Não transfere para si mesma.
    - O destino precisa ser instância de `Conta`.
    - Se faltar saldo na origem, a operação é abortada sem alterar o destino.
5. **Identidade (`id`):** Nasce `None` e é atribuída uma única vez, pelo repositório (`atribuir_id`). Uma segunda atribuição dispara `ValueError`.
6. **A mesma conta (`e_a_mesma_conta_que`):** Duas referências são a mesma conta se forem o mesmo objeto **ou** tiverem o mesmo `id`. Com um banco de dados, cada leitura cria um objeto novo para a mesma conta; comparar com `is` deixou de servir (ver a pergunta 3 da Entrega 4). Usado em `transferir`, no conciliador e no `CartaoCredito`.
7. **Especializações:**
    - `CarteiraFisica`: `permite_pagamento_eletronico` retorna `False`.
    - `ContaBancaria`: Exige `instituicao`; `permite_pagamento_eletronico` retorna `True`.

**Arquivo:** [`financeiro/dominio/conta.py`](financeiro/dominio/conta.py)

### Descrições dos Testes Unitários de Conta

- `test_cria_carteira_fisica_com_sucesso`: Garante a criação da carteira com saldo inicial e valida que `permite_pagamento_eletronico` é `False`.
- `test_cria_conta_bancaria_com_sucesso`: Garante a instanciação da conta bancária, valida atributos específicos e certifica que `permite_pagamento_eletronico` é `True`.
- `test_creditar_aumenta_saldo`: Garante que chamadas ao método `creditar` incrementam o saldo corretamente.
- `test_debitar_reduz_saldo`: Garante que chamadas ao método `debitar` decrementam o saldo disponível.
- `test_erro_debitar_saldo_insuficiente`: Valida a regra de proteção que impede que a conta fique com saldo negativo.
- `test_transferencia_entre_contas_com_sucesso`: Garante que `transferir` subtrai o saldo da conta de origem e adiciona à conta de destino.
- `test_erro_transferir_para_si_mesma`: Impede que uma conta transfira fundos para si mesma.
- `test_erro_transferir_destino_invalido`: Garante que passar algo que não seja uma `Conta` como destino levanta `TypeError`.
- `test_erro_transferir_saldo_insuficiente_preserva_destino`: Garante que, se a origem não tiver saldo para transferir, a operação é interrompida sem alterar o saldo do destino.
- `test_formatacao_saldo_brasileiro`: Valida a formatação de moeda brasileira com separador de milhar e centavos.
- `test_saldo_em_decimal_evita_erro_de_arredondamento_do_float`: Mostra que em `float` 0,1 + 0,2 não é 0,3, e que na `Conta`, com `Decimal`, o resultado é exato.

**Arquivo:** [`tests/dominio/test_conta.py`](tests/dominio/test_conta.py)

## 6. Módulo Cartão de Crédito e Fatura

### Regras de Negócio de Cartão e Fatura

1. **Cadastro do cartão (`Cartao`):** Exige `nome`, `limite` maior que zero, `dia_fechamento` entre 1 e 28 e uma `ContaBancaria` que paga a fatura (`conta_pagamento`). Carteira física não pode pagar fatura (`TypeError`).
2. **Limite acumulado:** `limite_disponivel` é o limite menos o total das faturas ainda não pagas. Uma compra maior que o limite disponível dispara `ValueError`. Na primeira entrega cada compra era comparada com o limite total, o que permitia estourar o limite com várias compras.
3. **Competência da fatura:** Compras feitas antes do dia de fechamento entram na fatura do mês; compras no dia do fechamento ou depois entram na fatura do mês seguinte (dezembro passa para janeiro do ano seguinte).
4. **Fatura (`Fatura`):** Agrupa as compras de um mês/ano. É criada pelo próprio cartão (composição) e expõe `total` e `paga`.
5. **Pagamento da fatura (`pagar(data)`):**
    - Debita o total de uma vez na conta vinculada e libera o limite.
    - Não permite pagar duas vezes nem pagar fatura vazia.
    - Se a conta não tiver saldo, o pagamento falha e a fatura continua em aberto.
    - **Não gera uma nova `Despesa`**: o gasto já foi registrado em cada compra. Registrar de novo contaria o mesmo gasto duas vezes.
6. **A fatura paga é um movimento bancário:** expõe `valor`, `sinal` (`"-"`), `data_movimento_bancario` (a data do pagamento) e `descricao`, para ser conciliada com a linha "pagamento de fatura" do extrato. Fatura em aberto tem `data_movimento_bancario` igual a `None` e fica fora da conciliação.

**Arquivo:** [`financeiro/dominio/cartao.py`](financeiro/dominio/cartao.py)

## 7. Módulo FormaPagamento (Strategy)

### Regras de Negócio de FormaPagamento

1. **Contrato da estratégia:** Define `descricao`, `validar_conta(conta)` (de qual tipo de conta pode sair) e `processar(conta, valor, data)` (o que acontece com o dinheiro).
2. **Comportamento padrão (à vista):** `processar` debita o valor da conta na hora. `Dinheiro`, `Pix`, `CartaoDebito` e `Transferencia` usam esse comportamento e mudam apenas a validação:
    - `Dinheiro`: aceita apenas `CarteiraFisica`.
    - `Pix` e `Transferencia`: aceitam contas com `permite_pagamento_eletronico` igual a `True`.
    - `CartaoDebito`: aceita apenas `ContaBancaria`.
3. **`CartaoCredito`:** Sobrescreve `processar`: não mexe no saldo, registra a compra na fatura do `Cartao` e consome o limite. Guarda a fatura em que a compra entrou. Exige que a despesa seja lançada na conta que paga a fatura.
4. **Igualdade:** Duas instâncias da mesma forma sem estado são iguais (`Pix() == Pix()`). Para o crédito, são iguais apenas se apontam para o mesmo cartão.
5. **Quando o valor aparece no extrato (`data_movimento_bancario`):** por padrão, no dia do lançamento. `Dinheiro` devolve `None` (dinheiro vivo não passa pelo banco) e `CartaoCredito` também (quem aparece no extrato é a fatura paga, não a compra).

**Arquivo:** [`financeiro/dominio/forma_pagamento.py`](financeiro/dominio/forma_pagamento.py)

### Descrições dos Testes Unitários de FormaPagamento

- `test_dinheiro_valido_com_carteira_fisica`: Garante que a forma `Dinheiro` aceita com sucesso uma `CarteiraFisica`.
- `test_erro_dinheiro_com_conta_bancaria`: Garante que tentar usar `Dinheiro` com uma `ContaBancaria` dispara `ValueError`.
- `test_pix_valido_com_conta_bancaria`: Garante que o `Pix` valida com sucesso qualquer conta bancária que suporte transações eletrônicas.
- `test_erro_pix_com_carteira_fisica`: Valida a recusa de transações `Pix` quando associadas a cédulas físicas da `CarteiraFisica`.
- `test_cartao_debito_valido_com_conta_bancaria`: Garante a aceitação de `CartaoDebito` vinculado a uma `ContaBancaria`.
- `test_erro_cartao_debito_com_carteira_fisica`: Garante que `CartaoDebito` não permite pagamento vindo de `CarteiraFisica`.
- `test_transferencia_valida_com_conta_eletronica`: Garante que `Transferencia` valida contas com suporte eletrônico.
- `test_igualdade_entre_formas_pagamento`: Valida que duas instâncias da mesma classe de pagamento são consideradas iguais (`==`).

**Arquivo:** [`tests/dominio/test_forma_pagamento.py`](tests/dominio/test_forma_pagamento.py)

### Descrições dos Testes Unitários de Cartão de Crédito

- `test_pix_e_debito_tiram_o_valor_da_conta_na_hora` / `test_dinheiro_tira_o_valor_da_carteira`: Garantem o comportamento padrão (à vista) da estratégia.
- `test_compra_no_credito_nao_mexe_no_saldo_e_consome_limite`: Garante que o crédito muda o comportamento: o saldo fica igual e o limite diminui.
- `test_limite_e_acumulado_entre_compras`: Garante que várias compras somadas não ultrapassam o limite.
- `test_compra_recusada_nao_entra_na_fatura`: Garante que uma compra acima do limite não é registrada.
- `test_compra_guarda_a_fatura_em_que_entrou`: Valida que a estratégia guarda a fatura da compra.
- `test_compra_apos_fechamento_vai_para_fatura_do_mes_seguinte` / `test_compra_em_dezembro_apos_fechamento_vai_para_janeiro`: Validam a regra do dia de fechamento, inclusive na virada do ano.
- `test_pagar_fatura_debita_conta_e_libera_limite`: Garante que pagar a fatura tira o dinheiro da conta e devolve o limite.
- `test_nao_paga_a_mesma_fatura_duas_vezes` / `test_nao_paga_fatura_vazia`: Impedem pagamentos inválidos.
- `test_pagar_fatura_sem_saldo_falha_e_mantem_fatura_em_aberto`: Garante que uma falha no pagamento não marca a fatura como paga.
- `test_compra_no_credito_exige_a_conta_que_paga_a_fatura`: Impede lançar a compra numa conta diferente da vinculada ao cartão.
- `test_cartao_com_dados_invalidos_e_rejeitado` / `test_fatura_tem_que_ser_paga_por_conta_bancaria`: Validam o cadastro do cartão.
- `test_parcela_de_financiamento_pode_ser_no_credito`: Prova que `GastoFixo`, por herdar de `Despesa`, já usa a estratégia sem nenhuma alteração.
- `test_compra_no_credito_conta_como_despesa_no_mes_da_compra`: Regime de competência: o gasto entra no fechamento do mês da compra, mesmo que a fatura seja paga depois.
- `test_igualdade_do_cartao_de_credito_depende_do_cartao`: Valida a igualdade entre estratégias de crédito.

**Arquivo:** [`tests/dominio/test_cartao_credito.py`](tests/dominio/test_cartao_credito.py)

## 8. Módulo Juros (Strategy)

### Regras de Negócio de Juros

1. **Contrato (`EstrategiaJuros`):** Todas as implementações recebem as mesmas entradas (capital, taxa por período e número de períodos) e devolvem o montante (`calcular_montante`) ou só a parte dos juros (`calcular_juros`).
2. **`JurosSimples`:** M = C × (1 + i × n). Os juros incidem sempre sobre o capital inicial.
3. **`JurosCompostos`:** M = C × (1 + i)ⁿ. Juros sobre juros.
4. **Validação centralizada:** Capital, taxa e períodos negativos disparam `ValueError`. A validação e o arredondamento ficam na classe base (`calcular_montante`); cada implementação escreve apenas a sua fórmula (`_montante_bruto`).
5. **Precisão:** Os cálculos usam `Decimal` e o resultado é arredondado para centavos com `quantize` (arredondamento comercial, `ROUND_HALF_UP`).

**Arquivo:** [`financeiro/dominio/juros.py`](financeiro/dominio/juros.py)

## 9. Módulo Rendimento (Strategy)

### Regras de Negócio de Rendimento

1. **Contrato (`EstrategiaRendimento`):** Dado o valor aplicado e quantos meses se passaram, informa quanto vale a aplicação (`calcular_saldo`) e quanto rendeu (`calcular_rendimento`).
2. **`SemRendimento`:** O valor não rende (reserva parada). É a estratégia padrão do `Investimento`, equivalente ao `SemDesconto` do e-commerce.
3. **`RendimentoPoupanca`:** Taxa mensal fixa, 0,5% ao mês por padrão. Simplificação consciente: a regra real da poupança usa TR e muda conforme a Selic.
4. **`RendimentoPrefixado`:** Taxa combinada no dia da aplicação, que não muda.
5. **Reaproveitamento por composição (`RendimentoTaxaFixa`):** Poupança e pré-fixado não refazem a conta de juros: guardam uma `EstrategiaJuros` (juros compostos por padrão) e delegam o cálculo a ela, como o `Cupom` reaproveita a `EstrategiaDesconto`.
6. **`RendimentoPosfixado`:** Rende um percentual de um índice que muda todo mês (ex.: 110% do CDI). Recebe a lista de taxas mensais do índice; se faltarem taxas para os meses pedidos, dispara `ValueError`.
7. **Validação:** Valor aplicado precisa ser maior que zero, meses não podem ser negativos e taxas precisam ser positivas.

**Arquivo:** [`financeiro/dominio/rendimento.py`](financeiro/dominio/rendimento.py)

## 10. Módulo Correção Monetária (Strategy)

### Regras de Negócio de Correção Monetária

1. **Contrato (`CorrecaoMonetaria`):** Corrige um valor pela variação de um índice ao longo de N meses (`corrigir`). As variações mensais são informadas pelo usuário e é obrigatório informar pelo menos uma.
2. **`CorrecaoIndiceAcumulado`:** Índices de inflação, em que as variações se acumulam: fator = (1 + v₁) × (1 + v₂) × … × (1 + vₙ).
3. **IPCA e INPC são instâncias, não classes:** O cálculo é idêntico; só muda a série de números. Criar uma classe para cada índice repetiria código.
4. **`CorrecaoSelic`:** Modelo da Receita Federal para restituições: soma das taxas mensais mais 1% no mês em que o valor é disponibilizado. É um algoritmo diferente (soma, não acumulação), por isso é uma classe própria.
5. **`percentual_acumulado`:** Mostra a variação total do período em %.
6. **Validação:** Valor e meses negativos, ou meses além das variações informadas, disparam `ValueError`.

**Arquivo:** [`financeiro/dominio/correcao_monetaria.py`](financeiro/dominio/correcao_monetaria.py)

### Descrições dos Testes Unitários de Juros, Rendimento e Correção Monetária

- **Juros:** `test_juros_simples_incidem_sempre_sobre_o_capital`, `test_juros_compostos_rendem_juros_sobre_juros` e `test_mesmas_entradas_resultados_diferentes_conforme_a_estrategia` provam que as mesmas entradas geram resultados diferentes conforme a estratégia. `test_zero_periodos_devolve_o_proprio_capital` e `test_juros_rejeitam_entradas_negativas` cobrem os limites.
- **Rendimento:** `test_poupanca_usa_taxa_padrao_de_meio_por_cento`, `test_prefixado_reaproveita_juros_compostos`, `test_posfixado_rende_percentual_do_indice_mes_a_mes` e `test_sem_rendimento_mantem_o_valor` conferem cada estratégia. `test_prefixado_aceita_outra_estrategia_de_juros_por_composicao` prova a composição. `test_posfixado_sem_taxas_suficientes_lanca_erro` e `test_taxa_zero_ou_negativa_e_rejeitada` cobrem os erros.
- **Investimento guardando a estratégia:** `test_investimento_calcula_saldo_pela_estrategia_guardada` (conta só meses completos), `test_investimento_para_de_render_no_vencimento`, `test_vencimento_antes_da_aplicacao_e_rejeitado`, `test_atualizar_rendimento_ate_alimenta_o_fechamento` e `test_investimento_sem_estrategia_nao_rende`.
- `test_nova_estrategia_funciona_sem_editar_investimento`: Cria uma regra de rendimento nova dentro do próprio teste e o `Investimento` funciona com ela sem nenhuma alteração (Open/Closed).
- **Correção monetária:** `test_ipca_e_inpc_sao_a_mesma_regra_com_series_diferentes`, `test_selic_soma_as_taxas_e_aplica_um_por_cento_no_ultimo_mes`, `test_percentual_acumulado_do_indice`, `test_correcao_sem_variacoes_suficientes_lanca_erro`, `test_correcao_exige_ao_menos_uma_variacao` e `test_correcao_rejeita_valor_ou_meses_negativos`.
- `test_ganho_real_desconta_a_inflacao_do_rendimento`: Combina estratégias: o saldo do CDB (rendimento) é comparado com o valor corrigido pelo IPCA (correção monetária).
- `test_juros_de_atraso_dependem_da_estrategia_passada` / `test_conta_paga_em_dia_nao_tem_juros`: A mesma conta atrasada gera juros diferentes conforme a estratégia passada por parâmetro.

**Arquivo:** [`tests/dominio/test_estrategias.py`](tests/dominio/test_estrategias.py)

## 11. Módulo Lancamento e Especializações (Receita, Despesa, GastoFixo, ContaRecorrente, Investimento)

### Regras de Negócio de Lançamentos

1. **Base Abstrata (`Lancamento`):** Unifica `valor` (`Decimal`), `data`, `conta`, `categoria` e `observacao`. Exige implementação de `_processar_saldo()` e `sinal`. Expõe `descricao` (a observação ou, se não houver, o nome da categoria) e `data_movimento_bancario` (por padrão, a própria data; a `Despesa` pergunta à sua forma de pagamento).
2. **Identidade e reconstituição:**
    - `id` nasce `None` e é atribuído uma única vez pelo repositório.
    - `reconstituir(id, valor, data, conta, categoria, observacao, **campos_proprios)` é a porta para reler um lançamento guardado **sem passar pelo construtor**: no construtor, criar o lançamento credita ou debita a conta, e reler não pode movimentar dinheiro de novo.
    - Cada subclasse declara em `CAMPOS_PROPRIOS` os atributos que acrescenta; `reconstituir` exige exatamente esses (faltando ou sobrando, dispara `TypeError`).
    - `reclassificar(categoria)` troca a categoria (por exemplo, de um lançamento importado como "A Classificar").
3. **Receita (`Receita`):** Representa entradas financeiras; executa `conta.creditar(valor)` e expõe o sinal `"+"`.
4. **Despesa Base (`Despesa`):** Representa saídas financeiras; valida a compatibilidade com a `FormaPagamento` e **delega a ela** o efeito no dinheiro (`forma_pagamento.processar(...)`). A despesa não sabe se é Pix, débito ou crédito. Expõe o sinal `"-"`.
5. **Gasto Fixo (`GastoFixo` herda de `Despesa`):**
    - Modela despesas contratuais ou financiamentos parcelados.
    - Valida consistência de parcelamento (`1 <= numero_parcela <= total_parcelas`).
    - Registra o `valor_esperado` (valor nominal) e calcula `diferenca_encargos` (`valor_pago - valor_esperado`).
6. **Conta Recorrente (`ContaRecorrente` herda de `Despesa`):**
    - Modela contas de consumo contínuo cujo valor varia a cada fatura (Luz, Água, Gás, etc.).
    - Exige mês e ano de competência e data de vencimento contratual.
    - Detecta pagamento com atraso via `pago_com_atraso` e informa `dias_atraso`.
    - `calcular_juros_atraso(estrategia, taxa_mensal)` recebe a **estratégia de juros por parâmetro** e calcula quanto o atraso custou (mês comercial de 30 dias, 1% ao mês por padrão).
7. **Ativo de Investimento (`Investimento` herda de `Lancamento`):**
    - Modela alocação de capital em ativos patrimoniais (CDB, Tesouro, LCI, etc.) e debita da conta de origem no ato da aplicação.
    - **Guarda a estratégia de rendimento como atributo** (`estrategia_rendimento`, padrão `SemRendimento`). O `indexador` agora vem da própria estratégia (ex.: `"110% CDI"`).
    - `saldo_em(data)` calcula o saldo pela estratégia, contando apenas meses completos e **parando no vencimento**. Vencimento anterior à aplicação dispara `ValueError`.
    - `atualizar_rendimento_ate(data)` grava esse saldo em `saldo_atualizado`; `atualizar_rendimento(novo_saldo)` continua existindo para ajuste manual (ex.: valor informado pelo banco).
    - `ganho_real(correcao, data)` recebe uma **correção monetária por parâmetro** e mostra quanto o investimento rendeu acima da inflação.
    - Expõe `rendimento_total` nominal e `rentabilidade_percentual`.

**Arquivo:** [`financeiro/dominio/lancamento.py`](financeiro/dominio/lancamento.py)

### Descrições dos Testes Unitários de Lançamentos

- `test_cria_despesa_debita_saldo_e_aplica_sinal_negativo`: Garante que `Despesa` reduz o saldo da conta e formata com `R$ XX,XX`.
- `test_cria_receita_credita_saldo_e_aplica_sinal_positivo`: Garante que `Receita` aumenta o saldo da conta e formata com `+ R$ XX,XX`.
- `test_cria_gasto_fixo_com_diferenca_de_encargos`: Valida a regra de parcelamento e o cálculo de juros/encargos pagos acima do valor esperado.
- `test_erro_parcela_maior_que_total`: Garante que parcelas inválidas (ex: parcela 13 de 12) disparam `ValueError`.
- `test_cria_conta_recorrente_e_detecta_atraso`: Certifica que contas de consumo recorrente registram competência e identificam pagamentos em atraso.
- `test_investimento_debita_conta_e_atualiza_rendimento`: Garante que o investimento debita a conta e calcula ganho nominal e rentabilidade percentual.

**Arquivo:** [`tests/dominio/test_lancamento.py`](tests/dominio/test_lancamento.py)

### Descrições dos Testes Unitários de Identidade

- `test_conta_e_lancamento_nascem_sem_identidade` / `test_identidade_e_atribuida_uma_unica_vez`: A identidade é dada uma única vez, por quem guarda.
- `test_criar_movimenta_o_saldo_mas_reconstituir_nao`: Prova a diferença entre criar e reconstituir.
- `test_reconstituir_exige_exatamente_os_campos_da_subclasse` / `test_investimento_reconstituido_guarda_o_saldo_atualizado`: A porta de reconstituição é explícita e completa.
- `test_reclassificar_troca_a_categoria` / `test_reclassificar_exige_categoria`: A regra usada pelo caso de uso `ReclassificarLancamento`.
- `test_mesmo_objeto_e_a_mesma_conta`, `test_objetos_diferentes_com_o_mesmo_id_sao_a_mesma_conta`, `test_contas_sem_identidade_so_sao_a_mesma_se_forem_o_mesmo_objeto`, `test_ids_diferentes_sao_contas_diferentes` e `test_transferir_para_a_mesma_conta_relida_do_banco_e_recusado`: O que significa ser "a mesma conta" quando os objetos vêm do banco.

**Arquivo:** [`tests/dominio/test_identidade.py`](tests/dominio/test_identidade.py)

## 12. Módulo Fechamento

### Regras de Negócio de Fechamento

1. **Definição de Período Obrigatória:** Todo fechamento representa um ciclo temporal específico identificado por `mes` (1 a 12) e `ano` ($\ge 2000$).
2. **Consistência Temporal:** Lançamentos adicionados via `adicionar_lancamento()` devem coincidir estritamente com o mês e o ano do fechamento.
3. **Agrupamentos Especializados:**
    - `total_receitas`, `total_despesas` e `resultado_liquido`.
    - `gastos_fixos` e `total_encargos_gastos_fixos` (soma de divergências contratuais).
    - `contas_recorrentes` e `total_contas_atrasadas`.
    - `total_investimentos_aportados`, `patrimonio_investido_total` e `rendimento_total_acumulado`.
4. **Indicador de Desempenho:** `taxa_poupanca_percentual` calcula $(\text{resultado\_liquido} / \text{total\_receitas}) \times 100$.
5. **Regime de Competência:** Uma compra no cartão de crédito entra como despesa no mês em que foi feita, mesmo que a fatura seja paga no mês seguinte.
6. **Consulta protegida (`lancamentos`):** Devolve uma cópia da lista; quem consulta (como o relatório) não consegue alterar o fechamento por fora.

**Arquivo:** [`financeiro/dominio/fechamento.py`](financeiro/dominio/fechamento.py)

### Descrições dos Testes Unitários de Fechamento

- `test_cria_fechamento_com_sucesso`: Garante a inicialização correta com mês e ano válidos.
- `test_fechamento_calcula_encargos_e_contas_atrasadas`: Garante separação de parcelas fixas com divergência de valor e sinalização de atraso.
- `test_fechamento_consolida_patrimonio_e_lucro_investimentos`: Valida o acompanhamento do capital inicial aportado versus patrimônio rendido.
- `test_erro_adicionar_lancamento_de_outro_mes_ou_ano`: Impede a inserção de lançamentos fora da competência.

**Arquivo:** [`tests/dominio/test_fechamento.py`](tests/dominio/test_fechamento.py)

## 13. Módulo ConciliadorBancario (revisado)

### Regras de Negócio de ConciliadorBancario

1. **Item de Extrato Imutável (`ItemExtrato`, em `dominio/extrato.py`, junto com o enum `Banco`):** Representa uma linha do extrato já interpretada pelo importador: `id_transacao`, `data`, `valor` (`Decimal`, negativo nas saídas) e `descricao_bruta`. Valor zero e identificador vazio disparam `ValueError`.
2. **Unicidade de Transações:** IDs repetidos no mesmo extrato disparam `ValueError`.
3. **Movimentos do sistema (`MovimentoBancario`):** O conciliador aceita qualquer objeto com `valor`, `sinal`, `data_movimento_bancario` e `descricao`. `Lancamento` e `Fatura` cumprem esse contrato.
    - `sincronizar_lancamentos` só considera lançamentos **desta conta** (pelo `e_a_mesma_conta_que`, e não pelo endereço do objeto) que passam pelo banco: compras no crédito e despesas em dinheiro ficam de fora.
    - `sincronizar_faturas` acrescenta as **faturas pagas** dos cartões cuja conta de pagamento é esta.
4. **Regra de pareamento:** Um item do extrato e um movimento formam um par quando têm o **mesmo valor**, o **mesmo sentido** (entrada ou saída, pelo `sinal`, o que também faz investimentos serem conciliados) e datas que diferem no máximo `tolerancia_dias` (padrão 0).
5. **Preferência pelo par exato:** A conciliação roda em duas passadas: primeiro só datas iguais, depois dentro da tolerância. Assim um par aproximado nunca "rouba" o movimento de um par exato.
6. **Resultado (`ResultadoConciliacao`):** Em vez de um dicionário, devolve um objeto com `conciliados` (pares, com `dias_de_diferenca`), `pendentes_no_extrato` (estão no banco e não foram lançados), `pendentes_no_sistema` (foram lançados e não aparecem no banco), `total_pendencias` e `status` (`StatusConciliacao.CONCILIADO` ou `PENDENTE`).
7. **Geração de lançamento (`gerar_lancamento_sugerido`):** Cria a `Receita` ou `Despesa` correspondente a um item pendente do extrato. Como qualquer lançamento, já altera o saldo da conta.

**Arquivo:** [`financeiro/dominio/conciliador.py`](financeiro/dominio/conciliador.py)

**Arquivo:** [`financeiro/dominio/extrato.py`](financeiro/dominio/extrato.py)

### Descrições dos Testes Unitários de ConciliadorBancario

- **Casos da entrega anterior, adaptados ao novo resultado:** `test_conciliacao_total_quando_todos_lancamentos_batem`, `test_detecta_movimentacoes_nao_lancadas_no_extrato`, `test_gerar_lancamento_sugerido_para_despesa_e_receita` e `test_impede_itens_duplicados_no_extrato`.
- `test_detecta_lancamento_do_sistema_que_nao_aconteceu_no_banco`: O outro lado da conciliação, que antes não era verificado.
- `test_mesmo_valor_mas_sentido_diferente_nao_concilia`: Uma entrada de R$ 80 não casa com uma saída de R$ 80.
- `test_lancamentos_de_outra_conta_sao_ignorados`: Só entram movimentos da conta que está sendo conciliada.
- `test_sem_tolerancia_um_dia_de_diferenca_fica_pendente` / `test_com_tolerancia_concilia_e_informa_a_diferenca`: A tolerância de dias e a informação da diferença no par.
- `test_par_exato_tem_preferencia_sobre_par_aproximado`: Garante as duas passadas da regra 5.
- `test_tolerancia_negativa_e_rejeitada`: Valida o parâmetro.
- `test_compras_no_credito_ficam_fora_e_a_fatura_paga_e_conciliada` / `test_fatura_ainda_nao_paga_nao_entra_na_conciliacao`: O cartão de crédito na conciliação.
- `test_investimento_e_conciliado_como_saida`: Antes, a aplicação nunca conciliava, porque o conciliador só aceitava `Receita` ou `Despesa`.
- `test_despesa_em_dinheiro_nunca_vai_para_a_conciliacao`: Dinheiro vivo não passa pelo banco.

**Arquivo:** [`tests/dominio/test_conciliador.py`](tests/dominio/test_conciliador.py)

## 14. Módulo RelatorioExtrato

### Regras de Negócio de RelatorioExtrato

1. **Consolidação Multidimensional:** Consome o `Fechamento` e o `ResultadoConciliacao` (já calculado), em vez do conciliador: assim o relatório não refaz a conciliação a cada número que precisa.
2. **Separação por Perfil de Despesa:** Classifica as saídas em Gastos Fixos (parcelados), Contas Recorrentes e Gastos Variáveis.
3. **Distribuição por Categoria:** Calcula os montantes e porcentagens de cada categoria sobre o gasto total.
4. **Acompanhamento de Ativos:** Agrupa a posição atualizada, o aporte original e o rendimento nominal e percentual de cada investimento.
5. **Estrutura Pronta para Gráficos (`dados_graficos`):** Expõe matrizes estruturadas para alimentar componentes visuais.
6. **Emissão de Extrato Textual (`gerar_extrato_texto`):** Produz um extrato detalhado para console ou exportação de texto.
7. **Pendências nos dois sentidos:** `movimentacoes_nao_contabilizadas()` (no extrato, não lançadas) e `lancamentos_nao_encontrados_no_banco()` (lançados, não encontrados no extrato).

**Arquivo:** [`financeiro/aplicacao/relatorio.py`](financeiro/aplicacao/relatorio.py)

### Descrições dos Testes Unitários de RelatorioExtrato

- `test_relatorio_dados_graficos_perfil_despesas_e_carteira`: Valida as séries de dados geradas para compor gráficos de perfil de gasto e investimentos.
- `test_extrato_texto_contem_detalhes_especializados`: Confirma que a string do extrato gerado apresenta todas as métricas detalhadas (parcelas, encargos, competências e rendimentos).

**Arquivo:** [`tests/aplicacao/test_relatorio.py`](tests/aplicacao/test_relatorio.py)

## 15. Módulo Leitores de Extrato (Simple Factory)

### Regras de Negócio dos Leitores

1. **Contrato (`Leitor`, em `aplicacao/portas.py`):** `ler(caminho)` devolve a lista de registros do arquivo, cada um como um dicionário de texto com os **nomes de campo do próprio arquivo**. O leitor entende o formato, mas não o banco: não sabe o que cada campo significa.
2. **`LeitorCSV`:** Usa a primeira linha como cabeçalho e descobre sozinho se o separador é vírgula ou ponto e vírgula. Remove espaços nas pontas e ignora linhas vazias.
3. **`LeitorJSON`:** Aceita uma lista de objetos ou um objeto com a chave `transacoes`, como numa resposta de API. Converte todos os valores para texto, para os importadores receberem sempre o mesmo tipo.
4. **`LeitorOFX`:** Lê o formato padrão de extrato bancário: cada bloco `<STMTTRN>` vira um registro, com as tags como chaves (`DTPOSTED`, `TRNAMT`, `FITID`, `MEMO`...). Como o OFX 1.x não fecha as tags de valor, a leitura é feita com expressões regulares, e não com um leitor de XML.
5. **Codificação:** Os três leitores tentam UTF-8 e, se falhar, Windows-1252, comum em extratos de bancos brasileiros.
6. **Fábrica (`CriadorLeitor`):** `criar_para(caminho)` escolhe o leitor pela extensão (`.csv`, `.json`, `.ofx`, sem diferenciar maiúsculas). Extensão desconhecida dispara `ValueError` listando os formatos aceitos.

**Arquivo:** [`financeiro/infraestrutura/leitores.py`](financeiro/infraestrutura/leitores.py)

### Descrições dos Testes Unitários dos Leitores

- `test_leitor_csv_le_registros_com_os_nomes_do_cabecalho`: Lê o extrato de exemplo do Nubank.
- `test_leitor_csv_aceita_ponto_e_virgula` / `test_leitor_csv_ignora_linhas_em_branco_e_espacos` / `test_leitor_csv_aceita_arquivo_em_windows_1252` / `test_leitor_csv_vazio_devolve_lista_vazia`: Variações reais de arquivos CSV.
- `test_leitor_json_le_os_mesmos_registros_que_o_csv`: O JSON de exemplo tem o mesmo conteúdo do CSV, e o resultado é igual.
- `test_leitor_json_aceita_lista_direta_e_converte_valores_para_texto` / `test_leitor_json_rejeita_estrutura_invalida`: Formatos aceitos e recusados.
- `test_leitor_ofx_transforma_cada_transacao_em_um_registro` / `test_leitor_ofx_rejeita_arquivo_que_nao_e_ofx`: Leitura do OFX do Banco do Brasil.
- `test_criador_escolhe_o_leitor_pela_extensao` / `test_criador_rejeita_formato_desconhecido`: A Simple Factory.

**Arquivo:** [`tests/infraestrutura/test_leitores.py`](tests/infraestrutura/test_leitores.py)

## 16. Módulo Importadores por Banco (Simple Factory)

### Regras de Negócio dos Importadores

1. **Contrato (`Importador`, em `aplicacao/portas.py`):** `importar(registros)` transforma os registros do leitor em uma lista de `ItemExtrato`. Na infraestrutura, a base `ImportadorPorCampos` implementa esse contrato com um **método-molde**: o fluxo (verificar os campos obrigatórios, converter cada registro, montar o item) é o mesmo para todos os bancos; cada subclasse só diz como ler a data, o valor, o identificador e a descrição.
2. **`ImportadorNubank`:** Campos `Data` (dd/mm/aaaa), `Valor` (ponto decimal, negativo nas saídas), `Identificador` e `Descrição`. Vale para o CSV e para o JSON, que usam os mesmos nomes de campo.
3. **`ImportadorBancoDoBrasil`:** Extrato em OFX: `DTPOSTED` (só os 8 primeiros dígitos, aaaammdd), `TRNAMT`, `FITID` e `MEMO` (ou `NAME`, se não houver `MEMO`).
4. **Erros claros:** Campo obrigatório faltando indica o número do registro, os campos e pergunta se o arquivo é mesmo daquele banco. Data ou valor inválido (ou valor zero) também indicam o registro.
5. **Fábrica (`CriadorImportador`):** `criar(banco)` recebe o enum `Banco` (`NUBANK`, `BANCO_DO_BRASIL`) e devolve o importador. O banco vem da configuração da conta, e não é adivinhado pelo conteúdo do arquivo.
6. **Os layouts são simplificados:** Os arquivos de exemplo em `dados/` são fictícios e seguem um layout baseado nos extratos desses bancos, não uma especificação oficial.

**Arquivo:** [`financeiro/infraestrutura/importadores.py`](financeiro/infraestrutura/importadores.py)

### Descrições dos Testes Unitários dos Importadores

- `test_nubank_converte_data_valor_identificador_e_descricao` / `test_nubank_importa_o_extrato_csv_de_exemplo`: Conversões do layout do Nubank.
- `test_nubank_csv_e_json_geram_os_mesmos_itens`: O importador não depende do formato do arquivo, só do banco.
- `test_nubank_campo_faltando_indica_o_registro_e_o_campo` / `test_nubank_dado_invalido_gera_erro_claro`: Mensagens de erro úteis.
- `test_banco_do_brasil_importa_o_extrato_ofx_de_exemplo` / `test_banco_do_brasil_usa_name_quando_nao_ha_memo`: Conversões do layout do Banco do Brasil.
- `test_extrato_de_um_banco_no_importador_de_outro_e_recusado`: Usar o importador errado gera erro, em vez de dados errados.
- `test_criador_escolhe_o_importador_pelo_banco` / `test_criador_exige_o_enum_banco`: A Simple Factory.

**Arquivo:** [`tests/infraestrutura/test_importadores.py`](tests/infraestrutura/test_importadores.py)

## 17. Módulo Exportação do Relatório (Factory Method)

### Regras de Negócio da Exportação

1. **Criador (`ExportadorRelatorio`):** `gerar(relatorio)` é o método-molde: monta sempre o mesmo roteiro (título, resumo do período, gastos por categoria e, se houver conciliação, a situação e as pendências dos dois lados). `exportar(relatorio, pasta, nome)` grava o arquivo com a extensão do formato e devolve o caminho.
2. **Factory Method (`criar_documento()`):** É abstrato no criador. Cada subclasse decide qual documento criar: `ExportadorCSV` → `DocumentoCSV`, `ExportadorHTML` → `DocumentoHTML`, `ExportadorMarkdown` → `DocumentoMarkdown`.
3. **Produto (`Documento`):** Recebe título e tabelas, com o tipo de cada coluna (texto, moeda, percentual, data), e cada formato decide como mostrar cada tipo:
    - `DocumentoCSV`: separador `;` e vírgula decimal (padrão do Excel em português), números sem "R$" para a planilha conseguir somar.
    - `DocumentoHTML`: página completa e pronta para imprimir, com valores formatados ("R$ 1.234,56") e caracteres especiais escapados.
    - `DocumentoMarkdown`: tabelas com valores alinhados à direita, para ler no GitHub.
4. **Tabela vazia:** No HTML e no Markdown, aparece "Nenhum item." em vez de a seção sumir.
5. **Sem PDF:** Gerar PDF exigiria uma biblioteca externa e não mudaria nada no padrão; o HTML pode ser impresso em PDF pelo navegador.

**Arquivo:** [`financeiro/infraestrutura/exportacao.py`](financeiro/infraestrutura/exportacao.py)

### Descrições dos Testes Unitários da Exportação

- `test_cada_exportador_cria_o_documento_do_seu_formato`: O factory method de cada subclasse.
- `test_roteiro_do_relatorio_e_o_mesmo_para_qualquer_formato`: Um exportador e um documento criados dentro do próprio teste registram as chamadas; prova que o roteiro é do método-molde e que um formato novo só precisa implementar `criar_documento()`.
- `test_sem_conciliacao_as_tabelas_de_conciliacao_nao_aparecem`: O relatório funciona sem conciliação.
- `test_csv_usa_ponto_e_virgula_e_numeros_sem_simbolo_de_moeda` / `test_html_e_uma_pagina_completa_com_valores_formatados` / `test_html_escapa_caracteres_especiais` / `test_markdown_gera_tabelas_com_valores_alinhados_a_direita`: O conteúdo de cada formato.
- `test_tabela_vazia_e_indicada_em_vez_de_sumir`: Regra 4.
- `test_exportar_grava_o_arquivo_com_a_extensao_do_formato`: A gravação em disco.

**Arquivo:** [`tests/infraestrutura/test_exportacao.py`](tests/infraestrutura/test_exportacao.py)

## 18. Módulo Repositórios (contratos, memória e SQLite)

### Regras de Negócio dos Repositórios

1. **Contratos no domínio (`dominio/repositorios.py`):** `RepositorioConta` e `RepositorioLancamento` dizem o que o domínio precisa guardar e consultar, falam a linguagem do negócio e devolvem **objetos completos**, nunca linhas ou dicionários.
2. **Operações:** `adicionar` (atribui o `id`), `obter`, `listar` (na ordem em que foram guardados) e `atualizar`. Em memória, `atualizar` parece redundante, porque o objeto guardado já é o mesmo; no SQLite, esquecê-lo perde os dados.
3. **Consultas do domínio em `RepositorioLancamento`:**
    - `listar_por_periodo(inicio, fim)`: os lançamentos do mês, para o fechamento.
    - `listar_da_conta(conta_id, inicio, fim)`: os lançamentos de uma conta num período, para a conciliação.
4. **O que esta etapa guarda, verificado no próprio contrato:** despesas só com dinheiro, Pix, débito ou transferência, e sem estabelecimento; investimentos sem rendimento, com poupança ou com pré-fixado com juros compostos. O resto dispara `LancamentoNaoPersistivelError` **nas duas implementações**: um repositório não pode aceitar o que o outro perderia.
5. **Verificação antes de criar (`verificar_forma_pagamento`, `verificar_rendimento`):** Criar uma despesa já debita a conta. Se o repositório só recusasse depois, a conta ficaria alterada sem lançamento. Por isso os casos de uso perguntam antes.
6. **A conta é guardada antes do lançamento:** o lançamento aponta para ela pelo `id`. Guardar um lançamento de uma conta sem `id` dispara `ContaNaoEncontradaError`.
7. **Memória (`repositorios_memoria.py`):** dicionários por `id`; `obter` devolve o próprio objeto guardado.
8. **SQLite (`repositorios_sqlite.py`):**
    - Tabela `conta` (com `tipo` bancária/carteira) e tabela única `lancamento`, com uma coluna `tipo` e colunas opcionais para cada subclasse.
    - **Dinheiro e taxas como `TEXT`**, não `REAL`: `REAL` é ponto flutuante e traria de volta o erro que o `Decimal` evita.
    - **Datas como `TEXT` ISO** (aaaa-mm-dd): a ordem dos textos é a ordem das datas, então `WHERE ... BETWEEN` e `ORDER BY` funcionam direto. Há índices em `data` e em `(conta_id, data)`.
    - A **categoria é guardada pelo nome** (como um valor): ela não tem identidade própria no sistema.
    - O lançamento aponta para a conta pelo `id`; o `RepositorioLancamentoSQLite` recebe o `RepositorioConta` por injeção para reconstituir a conta.
    - A conexão chega por injeção: `":memory:"` nos testes, um arquivo no programa.

**Arquivo:** [`financeiro/dominio/repositorios.py`](financeiro/dominio/repositorios.py)

**Arquivo:** [`financeiro/infraestrutura/repositorios_memoria.py`](financeiro/infraestrutura/repositorios_memoria.py)

**Arquivo:** [`financeiro/infraestrutura/repositorios_sqlite.py`](financeiro/infraestrutura/repositorios_sqlite.py)

### Descrições dos Testes dos Repositórios

- **Suíte de contrato (roda em memória e em SQLite, pela fixture `repos`):**
    - Contas: `test_adicionar_atribui_identidades_diferentes`, `test_obter_devolve_a_conta_bancaria_completa`, `test_carteira_fisica_volta_como_carteira_fisica`, `test_listar_na_ordem_em_que_foram_guardadas`, `test_atualizar_registra_o_novo_saldo`, `test_obter_inexistente_falha`, `test_atualizar_conta_nunca_adicionada_falha` e `test_conta_nao_pode_ser_adicionada_duas_vezes`.
    - Lançamentos completos: `test_adicionar_atribui_identidade`, `test_receita_volta_completa`, `test_despesa_volta_com_a_forma_de_pagamento`, `test_despesa_em_dinheiro_na_carteira`, `test_gasto_fixo_volta_com_as_parcelas`, `test_conta_recorrente_volta_com_vencimento_e_competencia` e `test_investimento_volta_com_a_estrategia_de_rendimento`.
    - `test_reler_um_lancamento_nao_movimenta_o_saldo_de_novo`: Reconstituir não é criar.
    - Consultas: `test_listar_na_ordem_em_que_foram_guardados`, `test_listar_por_periodo_inclui_os_limites_e_ordena_por_data` e `test_listar_da_conta_filtra_conta_e_periodo`.
    - Atualização e erros: `test_atualizar_registra_a_reclassificacao`, `test_atualizar_registra_o_rendimento_do_investimento`, `test_obter_inexistente_falha`, `test_atualizar_lancamento_nunca_adicionado_falha` e `test_conta_precisa_ser_guardada_antes_do_lancamento`.
    - O que não é guardado: `test_despesa_no_cartao_de_credito_e_recusada`, `test_despesa_com_estabelecimento_e_recusada` e `test_investimento_com_rendimento_nao_suportado_e_recusado`.
- **Só no SQLite:**
    - `test_os_dados_sobrevivem_ao_reinicio_do_programa`: Grava num **arquivo real** em diretório temporário, fecha a conexão, abre outra e confere conta, saldo e lançamentos.
    - `test_cada_leitura_devolve_um_objeto_novo` / `test_mudanca_sem_atualizar_nao_e_guardada` / `test_em_memoria_a_mesma_mudanca_parece_guardada`: A diferença de comportamento que a suíte de contrato não cobre.
    - `test_dinheiro_e_guardado_como_texto_exato_e_nao_como_real`, `test_criar_o_esquema_de_novo_nao_apaga_os_dados` e `test_lancamento_aponta_para_a_conta_pelo_id`: O mapeamento.

**Arquivo:** [`tests/infraestrutura/test_contrato_repositorios.py`](tests/infraestrutura/test_contrato_repositorios.py)

**Arquivo:** [`tests/infraestrutura/test_repositorios_sqlite.py`](tests/infraestrutura/test_repositorios_sqlite.py)

**Arquivo:** [`tests/infraestrutura/conftest.py`](tests/infraestrutura/conftest.py)

## 19. Módulo Casos de Uso e Portas da Aplicação

### Regras de Negócio dos Casos de Uso

1. **Uma classe por intenção, com um método `executar`:** um caso de uso não contém regra de negócio (essa mora no domínio). Ele busca os objetos nos repositórios, pede a eles que executem a regra e guarda o resultado.
2. **Cada um recebe só o que usa:**

    | Caso de uso | Colaboradores |
    |---|---|
    | `CadastrarConta`, `ListarContas` | `RepositorioConta` |
    | `RegistrarReceita`, `RegistrarDespesa`, `AplicarInvestimento` | `RepositorioConta`, `RepositorioLancamento`, `Transacao`, `BarramentoEventos` |
    | `ReclassificarLancamento` | `RepositorioLancamento`, `BarramentoEventos` |
    | `ListarLancamentosDoMes` | `RepositorioLancamento` |
    | `ImportarExtrato` | `FabricaLeitor`, `FabricaImportador` |
    | `ConciliarExtrato` | `ImportarExtrato`, `RepositorioConta`, `RepositorioLancamento`, `BarramentoEventos` |
    | `LancarPendenciasDoExtrato` | `RepositorioConta`, `RepositorioLancamento`, `RegraDeClassificacao`, `Transacao`, `BarramentoEventos` |
    | `GerarRelatorioMensal` | `RepositorioLancamento`, `Exportador` |
    | `ListarAuditoria` | `RegistroAuditoria` |

3. **O saldo novo é guardado junto, na mesma transação:** criar um lançamento altera o saldo da conta (regra do domínio), então `RegistrarReceita`, `RegistrarDespesa`, `AplicarInvestimento` e `LancarPendenciasDoExtrato` atualizam também a conta, dentro de um `with transacao:` (ver a seção 24). Os três primeiros compartilham esse ciclo numa classe base interna, `_RegistrarLancamento`.
4. **`ConciliarExtrato`** reaproveita `ImportarExtrato` em vez de receber as duas fábricas: conciliar pressupõe importar, e a forma de importar continua num lugar só. Ele consulta `listar_da_conta` e recusa carteira física (não tem extrato).
5. **`LancarPendenciasDoExtrato`** registra o que só estava no extrato. A categoria de cada movimento vem da corrente de classificação injetada (seção 25); o que nenhuma regra souber classificar entra em "A Classificar". Devolve, para cada um, o lançamento e a regra que decidiu (`PendenciaLancada`).
6. **`GerarRelatorioMensal`** monta o `Fechamento` com `listar_por_periodo` e entrega o `RelatorioExtrato` ao exportador.
7. **Portas (`aplicacao/portas.py`):** os contratos que a aplicação exige do mundo externo, escritos por ela. `Leitor` e `Importador` são `ABC` (a infraestrutura herda deles); `FabricaLeitor`, `FabricaImportador` e `Exportador` são `Protocol` (a aplicação só descreve o formato; um dublê de teste serve sem herança). Nesta entrega entraram `Transacao`, `BarramentoEventos`, `RegistroAuditoria` e `Notificador`, todas `ABC`.
8. **Consultas também são casos de uso:** `ListarLancamentosDoMes` e `ListarAuditoria` existem para o menu não precisar chamar repositório nenhum.
9. **Quem publica e quando:** todo caso de uso que muda um lançamento publica o fato **depois** de a transação confirmar. `ReclassificarLancamento` não publica nada se a categoria não mudou.

**Arquivo:** [`financeiro/aplicacao/portas.py`](financeiro/aplicacao/portas.py)

**Arquivo:** [`financeiro/aplicacao/casos_de_uso/contas.py`](financeiro/aplicacao/casos_de_uso/contas.py)

**Arquivo:** [`financeiro/aplicacao/casos_de_uso/lancamentos.py`](financeiro/aplicacao/casos_de_uso/lancamentos.py)

**Arquivo:** [`financeiro/aplicacao/casos_de_uso/extrato.py`](financeiro/aplicacao/casos_de_uso/extrato.py)

**Arquivo:** [`financeiro/aplicacao/casos_de_uso/relatorio_mensal.py`](financeiro/aplicacao/casos_de_uso/relatorio_mensal.py)

**Arquivo:** [`financeiro/aplicacao/casos_de_uso/auditoria.py`](financeiro/aplicacao/casos_de_uso/auditoria.py)

### Descrições dos Testes dos Casos de Uso

Rodam contra as duas configurações de armazenamento (fixtures `app` e `repos`).

- `test_cadastrar_conta_bancaria_e_carteira`.
- `test_registrar_receita_guarda_o_lancamento_e_o_novo_saldo`, `test_registrar_despesa_guarda_o_novo_saldo` e `test_aplicar_investimento_guarda_o_novo_saldo`: O saldo novo é guardado junto com o lançamento.
- `test_lancamento_em_conta_inexistente_falha`.
- `test_despesa_recusada_nao_mexe_no_saldo` / `test_investimento_recusado_nao_mexe_no_saldo`: A verificação antes de criar (regra 5 dos repositórios).
- `test_reclassificar_lancamento_guarda_a_categoria_nova` / `test_registrar_e_aplicar_guardam_o_lancamento_completo`.
- `test_importar_extrato_escolhe_leitor_pelo_arquivo_e_importador_pelo_banco`: Os três extratos de exemplo, com as peças reais.
- **Dublês no lugar das peças reais, sem editar nenhum caso de uso:**
    - `test_importar_extrato_com_leitor_fake_dispensa_arquivo`: Um `LeitorFake` devolve registros fixos; o caminho nem existe.
    - `test_conciliar_usa_os_lancamentos_guardados_da_conta_e_do_periodo`: Leitor fake com repositórios reais; ignora outra conta e outro mês.
    - `test_gerar_relatorio_mensal_usa_so_os_lancamentos_do_mes`: Um `ExportadorEspiao` registra o relatório em vez de gravar arquivo.
- `test_conciliar_o_extrato_de_exemplo`, `test_conciliar_carteira_fisica_falha` e `test_lancar_pendencias_e_conciliar_de_novo_fica_tudo_conciliado`.
- `test_gerar_relatorio_mensal_grava_o_arquivo`.
- **Quem publica (com um `BarramentoEspiao`, sem nenhum manipulador):**
    - `test_registrar_publica_lancamento_registrado_depois_de_guardar`: O espião relê o lançamento do repositório no momento em que recebe o evento. Se o fato fosse anunciado antes de guardado, a leitura falharia.
    - `test_os_tres_registros_publicam_o_tipo_certo`, `test_despesa_recusada_nao_publica_nada` e `test_reclassificar_publica_o_fato_so_quando_a_categoria_muda`.
    - `test_conciliar_publica_extrato_conciliado` e `test_lancar_pendencias_usa_o_classificador_injetado_e_publica_um_evento_por_lancamento`.
- **Atomicidade (só o SQLite desfaz):**
    - `test_sqlite_lancamento_e_saldo_sao_gravados_juntos_ou_nada`: Um repositório de contas que falha no `atualizar` simula uma queda entre as duas gravações; o lançamento já inserido é desfeito e nenhum evento sai.
    - `test_sqlite_lancar_pendencias_e_tudo_ou_nada`: Uma regra que falha no segundo item desfaz o primeiro.
- `test_listar_lancamentos_do_mes` e `test_listar_auditoria_mostra_os_fatos_na_ordem`: As consultas.

**Arquivo:** [`tests/aplicacao/test_casos_de_uso.py`](tests/aplicacao/test_casos_de_uso.py)

## 20. Módulo Raiz de Composição

### Regras de Negócio da Composição

1. **`montar_aplicacao(...)`** (`financeiro/composicao.py`) é o único lugar que conhece todas as camadas e escolhe as peças concretas. Fica fora das camadas porque precisa enxergar todas.
2. **Duas configurações de armazenamento:** `"memoria"` ou `"sqlite"` (com `caminho_banco`: `":memory:"` ou um arquivo). No SQLite, repositórios, transação e auditoria compartilham **uma** conexão e **uma** `TransacaoSQLite`: é o que permite agrupar gravações de repositórios diferentes.
3. **Quem reage a cada fato é decidido aqui:** `RegistrarAuditoria` é inscrito nos três eventos; `AlertarOrcamentoEstourado`, em `LancamentoRegistrado` e `LancamentoReclassificado`. Os casos de uso não sabem disso.
4. **O que fazer quando uma reação falha também é decidido aqui:** o barramento é criado com `ao_falhar`, que escreve `FALHA: <manipulador> não tratou <evento> (<erro>)` na auditoria e no log (`registrar_falha`, por padrão um *warning* do `logging`).
5. **A corrente de classificação é montada aqui:** `PorHistorico` → `PorPalavraChave(PALAVRAS_CHAVE)` → `CategoriaProvisoria`. Mudar uma regra ou a ordem muda só este arquivo.
6. **Parâmetros:** `orcamentos` ({categoria: limite mensal}), `notificador` (por padrão, o terminal), `registrar_falha` e `saida_alertas` (por onde o terminal escreve os alertas, para o `main.py` e os testes poderem redirecionar).
7. **Devolve uma `Aplicacao`**, a bandeja com os casos de uso prontos, mais o `barramento` (para um teste ou uma demonstração inscreverem uma reação nova). `fechar()` libera a conexão.
8. **Configuração desconhecida ou inválida** (armazenamento, formato de relatório, orçamento com limite zero) dispara `ValueError`.

**Arquivo:** [`financeiro/composicao.py`](financeiro/composicao.py)

### Descrições dos Testes da Composição

- `test_aplicacao_montada_executa_o_fluxo_completo`: Parametrizado (memória e SQLite) com o cenário de outubro inteiro.
- `test_com_sqlite_em_arquivo_os_dados_sobrevivem_a_uma_nova_montagem` / `test_em_memoria_uma_nova_montagem_comeca_vazia`: A diferença entre as duas configurações; no SQLite, a auditoria também sobrevive.
- `test_configuracao_desconhecida_ou_invalida_e_recusada`.
- **Eventos de ponta a ponta:**
    - `test_o_alerta_de_orcamento_sai_uma_vez_pelo_canal_configurado`.
    - `test_nova_reacao_entra_sem_tocar_nos_casos_de_uso`: Uma função anônima inscrita no barramento passa a receber os lançamentos; nenhum caso de uso foi aberto.
    - `test_reacao_que_falha_e_isolada_e_registrada`: Parametrizado. O canal de alertas cai; a despesa continua guardada, o saldo mudou, a auditoria tem o lançamento **e** a linha de `FALHA`, e o log recebeu a mesma mensagem.
    - `test_a_falha_de_uma_reacao_nao_impede_as_seguintes`.
- `test_a_classificacao_que_voce_corrigiu_vale_no_proximo_extrato_mesmo_depois_de_reiniciar`: A tarifa de outubro entra como "Tarifas Bancárias" (palavra-chave); a pessoa reclassifica como "Assinaturas"; o programa é fechado e aberto de novo; a tarifa de novembro já entra como "Assinaturas" (histórico).

**Arquivo:** [`tests/test_composicao.py`](tests/test_composicao.py)

## 21. Testes de Arquitetura

### Regras Verificadas

Os testes leem o código com `ast`, sem importar nada, e conferem quem importa quem:

1. `test_dominio_nao_conhece_as_outras_camadas`: o domínio não importa aplicação, infraestrutura, entrada nem a raiz de composição.
2. `test_aplicacao_nao_conhece_a_infraestrutura`: a aplicação não importa infraestrutura, entrada nem a raiz de composição.
3. `test_infraestrutura_nao_conhece_a_raiz_de_composicao`: nem a entrada.
4. `test_entrada_nao_conhece_a_infraestrutura`: a entrada pede o sistema montado à raiz de composição; quem conhece as peças concretas é ela.
5. `test_nenhuma_camada_interna_importa_a_entrada`.
6. `test_main_so_conhece_a_composicao_e_a_entrada`: o `main.py` não importa domínio, aplicação nem infraestrutura.
7. `test_dominio_e_aplicacao_nao_falam_com_banco_nem_com_arquivos`: domínio e aplicação não importam `sqlite3`, `csv`, `json` nem `logging`.
8. `test_nao_ha_modulos_soltos_alem_da_raiz_de_composicao`: todo arquivo do pacote mora numa das quatro camadas; só `composicao.py` fica de fora.

**Arquivo:** [`tests/test_arquitetura.py`](tests/test_arquitetura.py)

## 22. Módulo Eventos de Domínio e Barramento

### Regras de Negócio dos Eventos

1. **Um evento é um fato:** nome no passado, `@dataclass(frozen=True)`, mora no **domínio** (`dominio/eventos.py`), porque "o lançamento foi registrado" é uma afirmação sobre o negócio.
2. **Os três fatos:**
    - `LancamentoRegistrado`: um lançamento foi guardado e o saldo já mudou. Traz `lancamento_id`, `conta_id`, `tipo`, `e_despesa`, `valor`, `data`, `categoria` e `descricao`.
    - `LancamentoReclassificado`: um lançamento guardado mudou de categoria. Traz a categoria anterior e a nova.
    - `ExtratoConciliado`: o extrato de uma conta foi conferido num período. Traz o banco, o período, o status e as contagens.
3. **Carregam identificadores e valores, não objetos** (ver a pergunta 3 da Entrega Final). Os métodos de classe `de(...)` montam o evento a partir do objeto do domínio.
4. **Só vira evento o que já foi guardado:** `LancamentoRegistrado.de(lancamento)` recusa um lançamento sem `id`.
5. **Barramento (`BarramentoEventos`, porta da aplicação):** `inscrever(tipo, manipulador)` e `publicar(evento)`. Quem publica não conhece quem assina.
6. **`BarramentoEmMemoria` (infraestrutura):** síncrono (`publicar` só volta depois de todos os manipuladores), assinatura pelo **tipo exato**, na ordem de inscrição. Sem `ao_falhar`, o erro de um manipulador **sobe** e os seguintes não rodam; com `ao_falhar`, o erro vai para essa função e os seguintes continuam. O padrão é propagar: ninguém tem uma falha engolida sem ter pedido.
7. **Um manipulador é qualquer coisa que se chame com o evento:** uma função ou um objeto com `__call__`.

**Arquivo:** [`financeiro/dominio/eventos.py`](financeiro/dominio/eventos.py)

**Arquivo:** [`financeiro/aplicacao/portas.py`](financeiro/aplicacao/portas.py)

**Arquivo:** [`financeiro/infraestrutura/barramento_em_memoria.py`](financeiro/infraestrutura/barramento_em_memoria.py)

### Descrições dos Testes dos Eventos e do Barramento

- `test_lancamento_registrado_copia_os_dados_do_lancamento` / `test_receita_nao_e_despesa_e_subclasse_de_despesa_e`.
- `test_evento_e_imutavel`: Atribuir a um campo lança `FrozenInstanceError`.
- `test_o_fato_nao_muda_quando_o_lancamento_muda_depois`: Reclassificar o lançamento depois não reescreve o evento.
- `test_lancamento_sem_id_nao_vira_evento`, `test_lancamento_reclassificado_guarda_a_categoria_anterior_e_a_nova` e `test_extrato_conciliado_resume_o_resultado`.
- Barramento: `test_entrega_a_quem_se_inscreveu_no_tipo_na_ordem_de_inscricao`, `test_assinatura_e_pelo_tipo_exato`, `test_publicar_sem_inscritos_nao_faz_nada` e `test_um_manipulador_pode_inscrever_outro_sem_alterar_a_entrega_em_curso`.
- As duas posturas: `test_sem_ao_falhar_o_erro_sobe_e_os_seguintes_nao_rodam`, `test_com_ao_falhar_os_seguintes_continuam` e `test_ao_falhar_recebe_o_evento_o_manipulador_e_o_erro`.

**Arquivo:** [`tests/dominio/test_eventos.py`](tests/dominio/test_eventos.py)

**Arquivo:** [`tests/infraestrutura/test_barramento_em_memoria.py`](tests/infraestrutura/test_barramento_em_memoria.py)

## 23. Módulo Manipuladores, Orçamento e Auditoria

### Regras de Negócio dos Manipuladores

1. **`RegistrarAuditoria`** reage a **qualquer** fato e escreve uma linha legível no `RegistroAuditoria`, começando pelo nome do evento (ex.: `LancamentoRegistrado: lançamento 3 (Despesa) de R$ 215,30 em 05/10/2026, conta 1, categoria Moradia`). É uma ideia só ("registre o que acontece") num lugar só.
2. **`AlertarOrcamentoEstourado`** reage a `LancamentoRegistrado` e `LancamentoReclassificado`. Se o lançamento é uma despesa de uma categoria com orçamento, soma de novo, no repositório, as despesas daquela categoria no mês (o evento é publicado depois de guardar, então a soma já o inclui) e avisa pelo `Notificador`.
3. **Avisa só uma vez:** o alerta sai só para a despesa que **cruzou** o limite (`Orcamento.foi_estourado_por`). Sem isso, cada despesa depois do estouro repetiria o mesmo aviso.
4. **Os manipuladores não engolem erros:** se o notificador falhar, a exceção sobe. Quem decide isolar é o barramento, configurado na raiz de composição.
5. **`Orcamento` (domínio):** categoria e limite mensal, os dois obrigatórios, limite maior que zero. Gastar exatamente o limite não estoura.
6. **`RegistroAuditoria` (porta):** `registrar(entrada)` e `entradas()`. Entrada vazia é recusada; `entradas()` devolve uma cópia.
7. **Duas implementações:** em memória e em **SQLite** (tabela `auditoria`, com o momento de cada linha, dado por um relógio injetado). A trilha é persistida de propósito: a linha de `FALHA` é o único sinal de que uma reação ficou pela metade.
8. **`Notificador` (porta) e `NotificadorTerminal`:** escreve `[ALERTA] <mensagem>` numa função injetada (por padrão, `print`).

**Arquivo:** [`financeiro/aplicacao/manipuladores.py`](financeiro/aplicacao/manipuladores.py)

**Arquivo:** [`financeiro/dominio/orcamento.py`](financeiro/dominio/orcamento.py)

**Arquivo:** [`financeiro/infraestrutura/auditoria.py`](financeiro/infraestrutura/auditoria.py)

**Arquivo:** [`financeiro/infraestrutura/notificacao.py`](financeiro/infraestrutura/notificacao.py)

### Descrições dos Testes dos Manipuladores

Cada manipulador é testado **sozinho**, recebendo um evento montado à mão, sem barramento nem caso de uso.

- `test_auditoria_escreve_uma_linha_com_o_nome_do_evento`, `test_auditoria_serve_aos_tres_tipos_de_evento` e `test_descrever_um_evento_desconhecido_nao_quebra`.
- `test_avisa_uma_vez_quando_a_despesa_cruza_o_limite`: R$ 1.200 não avisa; R$ 215,30 cruza o limite e avisa; R$ 50 depois não repete.
- `test_so_soma_despesas_da_mesma_categoria_e_do_mesmo_mes`, `test_ignora_receita_e_categoria_sem_orcamento` e `test_reclassificar_para_a_categoria_pode_estourar`.
- `test_a_falha_do_notificador_sobe_para_quem_chamou`.
- Orçamento: `test_orcamento_invalido_e_recusado`, `test_limite_vira_decimal_exato`, `test_gastar_exatamente_o_limite_nao_estoura`, `test_so_o_lancamento_que_cruza_o_limite_estoura_o_orcamento` e `test_mensagem_de_estouro_em_reais`.
- **Contrato do registro de auditoria (memória e SQLite):** `test_comeca_vazio`, `test_devolve_as_entradas_na_ordem`, `test_alterar_a_lista_devolvida_nao_altera_a_trilha` e `test_entrada_vazia_e_recusada`. Só no SQLite: `test_trilha_sobrevive_ao_reinicio_do_programa` e `test_guarda_o_momento_pelo_relogio_injetado`.
- `test_notificador_terminal_marca_a_mensagem_como_alerta`.

**Arquivo:** [`tests/aplicacao/test_manipuladores.py`](tests/aplicacao/test_manipuladores.py)

**Arquivo:** [`tests/dominio/test_orcamento.py`](tests/dominio/test_orcamento.py)

**Arquivo:** [`tests/infraestrutura/test_auditoria_e_transacao.py`](tests/infraestrutura/test_auditoria_e_transacao.py)

## 24. Módulo Transação

### Regras de Negócio da Transação

1. **`Transacao` (porta da aplicação)** é usada com `with transacao:`. Tudo o que for gravado dentro do bloco fica, ou nada fica.
2. **`TransacaoSQLite`** pode ser aninhada: cada `with` aumenta a profundidade, e só o bloco mais de fora faz `COMMIT` (deu certo) ou `ROLLBACK` (alguma exceção escapou).
3. **Os repositórios SQLite não confirmam sozinhos:** gravam dentro de uma `TransacaoSQLite`. Se um caso de uso abriu uma transação maior, a gravação entra nela. Usados sozinhos (como na suíte de contrato), cada gravação é a sua própria transação.
4. **`TransacaoMemoria` não desfaz nada:** em memória não há o que confirmar, e o que já foi alterado nos objetos continua alterado. É um limite consciente: quem garante o tudo-ou-nada é o SQLite.

**Arquivo:** [`financeiro/infraestrutura/repositorios_sqlite.py`](financeiro/infraestrutura/repositorios_sqlite.py)

**Arquivo:** [`financeiro/infraestrutura/repositorios_memoria.py`](financeiro/infraestrutura/repositorios_memoria.py)

### Descrições dos Testes da Transação

- `test_transacao_confirma_ao_sair_sem_erro` e `test_transacao_desfaz_tudo_se_uma_excecao_escapar`.
- `test_so_a_transacao_de_fora_confirma`: Um bloco interno termina, mas o erro no externo desfaz também o que o interno gravou.
- Nos casos de uso: `test_sqlite_lancamento_e_saldo_sao_gravados_juntos_ou_nada` e `test_sqlite_lancar_pendencias_e_tudo_ou_nada` (seção 19).

**Arquivo:** [`tests/infraestrutura/test_auditoria_e_transacao.py`](tests/infraestrutura/test_auditoria_e_transacao.py)

## 25. Módulo Classificação Automática (Chain of Responsibility, padrão bônus)

### Regras de Negócio da Classificação

1. **Um elo (`RegraDeClassificacao`)** tenta classificar um `ItemExtrato`. Se souber, devolve uma `Classificacao` (a categoria e o nome da regra que decidiu); se não souber, repassa ao próximo.
2. **O roteiro é fixo na classe base:** `classificar` chama `_tentar` e, se o resultado for `None`, repassa. Os elos concretos só implementam `_tentar`.
3. **Os três elos:**
    - `PorHistorico`: repete a categoria que a pessoa já deu ao **mesmo movimento do banco** (mesma descrição, sem diferenciar acentos e maiúsculas), olhando do mais novo para o mais antigo. Ignora o que ainda está em "A Classificar" e os lançamentos que não vieram do extrato.
    - `PorPalavraChave`: a primeira palavra-chave encontrada na descrição decide; a ordem do dicionário é a prioridade.
    - `CategoriaProvisoria`: o fim da corrente; sempre devolve "A Classificar".
4. **A ordem importa:** o histórico vem antes das palavras-chave, porque uma decisão da pessoa vale mais que uma regra fixa.
5. **Uma corrente sem elo final que sempre decide** falha com `LookupError` e uma mensagem clara, em vez de devolver nada.
6. **`montar_corrente(*regras)`** liga os elos na ordem dada e devolve o primeiro. A corrente é montada na raiz de composição e injetada em `LancarPendenciasDoExtrato`.

**Arquivo:** [`financeiro/dominio/classificacao.py`](financeiro/dominio/classificacao.py)

### Descrições dos Testes da Classificação

- Cada elo sozinho: `test_palavra_chave_ignora_acento_e_maiusculas`, `test_palavra_chave_segue_a_ordem_do_dicionario`, `test_palavra_chave_sem_regras_e_recusada`, `test_historico_repete_a_decisao_mais_recente_e_ignora_a_provisoria`, `test_historico_so_olha_lancamentos_vindos_do_extrato` e `test_provisoria_sempre_decide`.
- A corrente:
    - `test_corrente_passa_adiante_ate_alguem_decidir`.
    - `test_quem_decide_interrompe_a_corrente`: Um elo espião depois da palavra-chave nunca é consultado.
    - `test_a_ordem_da_corrente_decide_quem_vence`: A mesma tarifa vira "Assinaturas" ou "Tarifas Bancárias" conforme a ordem.
    - `test_corrente_sem_elo_final_falha_com_mensagem_clara` e `test_corrente_vazia_e_recusada`.
- De ponta a ponta: `test_a_classificacao_que_voce_corrigiu_vale_no_proximo_extrato_mesmo_depois_de_reiniciar` (seção 20).

**Arquivo:** [`tests/dominio/test_classificacao.py`](tests/dominio/test_classificacao.py)

## 26. Camada de Entrada (cenários, menu e `main.py`)

### Regras de Negócio da Entrada

1. **`financeiro/entrada/` é a quarta camada:** importa domínio, aplicação e a raiz de composição, **nunca a infraestrutura**; ninguém de dentro a importa.
2. **Recebe o sistema pronto:** cenários e menu recebem uma `Aplicacao` e só chamam `app.<caso_de_uso>.executar(...)`. Nenhuma regra de negócio mora aqui.
3. **`entrada` e `saida` são injetadas** (por padrão, `input` e `print`): o teste passa uma sessão roteirizada e uma lista.
4. **Cenários (`cenario.py`):**
    - `outubro`: cadastra o mês (só se o banco estiver vazio), concilia o extrato, lança as pendências (com `--lancar-pendencias`), gera o relatório e mostra as últimas linhas da auditoria.
    - `falha-no-alerta`: monta o sistema com um `CanalDeAlertasForaDoAr` e registra a despesa que estoura o orçamento. Roda num banco em memória, para a simulação não se misturar aos dados guardados.
5. **Menu (`menu.py`):** dez opções (contas, receitas, despesas, lançamentos do mês, reclassificar, conciliar, lançar pendências, relatório e auditoria). A última conciliação vive só durante a sessão; lançar as pendências a esquece, para não lançar duas vezes.
6. **Erros viram mensagens:** o menu é a fronteira do sistema. `ValueError`, `TypeError`, `LookupError`, conta ou lançamento não encontrado e arquivo inexistente viram `Erro: ...` e o menu continua. Valores aceitam `1234.56`, `1234,56` e `1.234,56`; datas são `dd/mm/aaaa`.
7. **`main.py`** fica na raiz do projeto: lê os argumentos, pede o sistema montado (com os orçamentos do cenário e a saída dos alertas) e o entrega ao cenário ou ao menu. Não conhece domínio, aplicação nem infraestrutura.

**Arquivo:** [`financeiro/entrada/cenario.py`](financeiro/entrada/cenario.py)

**Arquivo:** [`financeiro/entrada/menu.py`](financeiro/entrada/menu.py)

**Arquivo:** [`main.py`](main.py)

### Descrições dos Testes da Entrada

- Menu, com um `Roteiro` no lugar do teclado:
    - `test_cadastrar_conta_bancaria_e_carteira` e `test_fluxo_de_um_mes_pelo_menu` (receita, despesa, lançamentos do mês, reclassificação e auditoria).
    - `test_conciliar_e_lancar_pendencias_pelo_menu`: Lança as 9 pendências já classificadas; na segunda vez, avisa que não há nada a lançar.
    - `test_gerar_relatorio_pelo_menu`.
    - `test_erros_viram_mensagens_e_o_menu_continua`: Doze casos (conta inexistente, número, valor e data inválidos, valor negativo, forma de pagamento inválida, mês 13, lançamento inexistente, arquivo inexistente, formato não suportado, saldo insuficiente e opção inválida). Em todos, o menu segue e a conta não muda.
    - `test_dinheiro_so_sai_da_carteira`: A regra é do domínio; o menu só traduz o erro.
- Cenários: `test_cenario_outubro_conta_a_historia_do_mes` e `test_cenario_da_falha_mostra_o_lancamento_guardado_e_a_falha_na_auditoria`.
- `main.py` com arquivo real:
    - `test_cenario_rodado_duas_vezes_nao_cadastra_de_novo_e_guarda_a_auditoria`: Mesmo saldo nas duas, o alerta sai uma vez só, e a trilha passa de 8 para 9 linhas.
    - `test_lancar_pendencias_concilia_tudo_na_execucao_seguinte`, `test_cenario_da_falha_nao_mexe_no_banco_da_pessoa`, `test_menu_com_arquivo_guarda_os_dados_entre_duas_execucoes` e `test_armazenamento_em_memoria_comeca_sempre_do_zero`.

**Arquivo:** [`tests/entrada/test_menu.py`](tests/entrada/test_menu.py)

**Arquivo:** [`tests/entrada/test_cenario.py`](tests/entrada/test_cenario.py)

**Arquivo:** [`tests/test_main.py`](tests/test_main.py)

## 27. Validação Geral

Para verificar a integridade da suíte de testes com todas as novas classes:

```bash
pytest -v
```

Para rodar só uma camada, ou só a suíte de contrato dos repositórios:

```bash
pytest tests/dominio
pytest tests/infraestrutura/test_contrato_repositorios.py -v
```

Para mostrar a persistência, rode o programa duas vezes; para ver uma reação falhando, rode o cenário da falha; para usar o sistema, abra o menu:

```bash
python main.py
python main.py
python main.py --cenario falha-no-alerta
python main.py menu
```

## 28. Decisões de Projeto

### Entrega Final

#### 1. Quais padrões você usou e para qual problema? Qual era a dor antes de cada um?

| Padrão | Onde | A dor antes dele |
|---|---|---|
| **Strategy** | `FormaPagamento`, `EstrategiaJuros`, `EstrategiaRendimento`, `CorrecaoMonetaria` | A forma de pagamento muda o que acontece com o dinheiro (o crédito vai para a fatura, o resto sai do saldo). Sem a estratégia, a `Despesa` teria um `if` por forma, e cada forma nova abriria a `Despesa`. O mesmo vale para os rendimentos e os índices. |
| **Simple Factory** | `CriadorLeitor`, `CriadorImportador` | O `if` "CSV, OFX ou JSON?" e "Nubank ou BB?" estaria em quem usa o leitor. A escolha depende de um dado simples, e uma fábrica concentra a decisão. |
| **Factory Method** | `ExportadorRelatorio.criar_documento()` | Cada formato de relatório tem um documento próprio, mas o roteiro do relatório é o mesmo. |
| **Template Method** | `ImportadorPorCampos.importar`, `ExportadorRelatorio.gerar`, `RegraDeClassificacao.classificar` | O mesmo roteiro repetido em cada subclasse, só com um passo diferente. |
| **Injeção de dependências + raiz de composição** | `composicao.py` | Objetos que criavam as próprias dependências não podiam ser testados com dublês. |
| **Repository** | `RepositorioConta`, `RepositorioLancamento` | Os dados viviam só na memória, e o domínio teria de saber de SQL para guardá-los. |
| **Data Mapper** | `repositorios_sqlite.py` | Traduzir objeto em linha (Decimal em TEXT, hierarquia de lançamentos numa tabela) sem o domínio saber. |
| **Ports & Adapters** | `aplicacao/portas.py` e a infraestrutura | Na entrega 4, a aplicação importava classes concretas da infraestrutura só para as anotações de tipo (3 violações no primeiro teste de arquitetura). |
| **Observer / Publish-Subscribe** | `BarramentoEventos`, manipuladores | Cada reação nova a um lançamento (auditoria, alerta) seria uma linha a mais dentro de três casos de uso de registro. |
| **Unidade de trabalho (simplificada)** | `Transacao` | Registrar um lançamento eram duas gravações em transações separadas: uma queda entre elas deixava o lançamento sem o saldo novo. |
| **Chain of Responsibility** (bônus) | `dominio/classificacao.py` | Tudo o que vinha do extrato entrava como "A Classificar" (ver "Padrão bônus", abaixo). |

#### 2. Quais padrões você considerou e recusou? Por que não eram necessários?

- **State:** considerei para a `Fatura` (aberta, paga). Recusei porque são dois estados, e a única diferença de comportamento é "fatura paga não aceita compra". Um atributo `paga` e uma verificação resolvem; objetos de estado seriam cerimônia. O lançamento também não tem estados com comportamento diferente (não existe "pendente" ou "estornado" no sistema).
- **Composite:** seria o encaixe natural para subcategorias (Alimentação → Mercado, Restaurantes). Recusei porque ninguém pediu subcategorias: as categorias são planas e o relatório agrupa por elas sem dificuldade. Seria um padrão sem dor.
- **Decorator:** considerei para medir o tempo da importação. Não havia problema de desempenho nem pedido de log; seria um padrão para pontuar.
- **Builder:** os testes montam lançamentos com argumentos nomeados, e em Python isso basta.
- **Command com handler:** os casos de uso já têm um `executar`. Sem fila, histórico ou desfazer, um objeto de comando por operação seria só mais uma classe.
- **Singleton:** recusado de propósito, porque a raiz de composição entrega uma instância compartilhada sem esconder a dependência. Uma ressalva honesta: o cadastro de categorias (`Categoria._cadastradas`, um atributo de classe) funciona como um estado global, com o mesmo problema que o Singleton tem. Os testes precisam limpá-lo (`tests/conftest.py`). Está nas limitações.
- **ORM:** ver a pergunta 6.

#### 3. Que fatos o seu sistema anuncia? Por que esses e não outros? Os eventos carregam objetos ou identificadores?

**Três fatos:** `LancamentoRegistrado`, `LancamentoReclassificado` e `ExtratoConciliado`. O critério foi: anunciar o que **muda o dinheiro ou a classificação do dinheiro**, porque é isso que interessa a mais de uma parte. A auditoria quer todos. O alerta de orçamento quer saber de toda despesa nova, e também de toda despesa que **mudou** de categoria: reclassificar R$ 300 para "Moradia" pode estourar o orçamento tanto quanto lançar R$ 300 novos.

**O que ficou de fora:**
- `ContaCadastrada`: ninguém além da auditoria reagiria, e cadastrar uma conta não movimenta dinheiro.
- `RelatorioGerado`: é uma consulta que grava um arquivo, não muda nada no sistema.
- `OrcamentoEstourado`: hoje é a **conclusão** de um manipulador, com um único interessado (o notificador). Se aparecesse um segundo (um e-mail **e** um push, por exemplo), valeria virar um evento publicado pelo próprio manipulador.

**Carregam identificadores e valores, não objetos.** O `LancamentoRegistrado` traz o `lancamento_id` e o `conta_id`, mais os valores que os manipuladores usam (`valor`, `data`, `categoria`, `e_despesa`). Os motivos:
1. O `Lancamento` é mutável: pode ser reclassificado depois. Um evento que carregasse o objeto mudaria junto, e um fato não pode mudar. O teste `test_o_fato_nao_muda_quando_o_lancamento_muda_depois` mostra isso.
2. Diferente do `Cliente` do e-commerce, tudo o que o evento referencia é **persistido**: quem precisar do objeto inteiro o busca pelo id.
3. Valores simples permitiriam mandar o evento para outro processo sem levar o grafo de objetos junto (pergunta 8).

O que o evento precisou carregar para o alerta funcionar: a categoria, a data (para saber o mês), o valor (para saber se **este** lançamento cruzou o limite) e `e_despesa` (receitas e investimentos não contam). A **soma** do mês o manipulador busca no repositório.

#### 4. Se uma reação a um evento falha, o que acontece? Você propaga ou isola? Como a falha é vista por alguém?

**Isolo e registro.** Quando o evento sai, o lançamento já está guardado e o saldo já mudou: o dinheiro saiu da conta. A auditoria e o alerta são **consequências** disso, não parte do registro. Se o erro do alerta subisse, o sistema contaria três versões da mesma história: o banco diria "guardado", a auditoria (se rodou antes) diria "registrado" e a tela diria "erro". A pessoa tentaria de novo e registraria a despesa duas vezes.

**Como foi implementado:** o barramento tem um `ao_falhar` opcional. Sem ele, o erro sobe (o padrão; ninguém tem uma falha engolida sem ter pedido). A raiz de composição liga o isolamento e decide o que fazer com a falha: escrever `FALHA: AlertarOrcamentoEstourado não tratou LancamentoRegistrado (ConnectionError: canal de alertas indisponível)` na auditoria e um *warning* no log.

**Como a falha é vista:**
- No terminal, na hora, pelo *warning* do log.
- Na trilha de auditoria, que é **persistida no SQLite** e aparece no fim do cenário e na opção 10 do menu. Persistir a auditoria foi uma decisão tomada por causa disso: com a trilha só em memória, a linha de falha sumiria ao fechar o programa, e isolar seria o mesmo que esconder.

**O que não está resolvido:**
- Ninguém é **avisado** proativamente de uma linha de `FALHA`: alguém precisa olhar.
- Não há nova tentativa. E repetir não seria trivial: o `AlertarOrcamentoEstourado` decide se avisa olhando a soma **atual** do mês. Reprocessado dias depois, com outras despesas já lançadas, ele pode concluir que o estouro não foi causado por aquela despesa e não avisar. O `RegistrarAuditoria` também não é idempotente: rodado duas vezes, escreve duas linhas.

**A provocação pedida no Capítulo 22:** `python main.py --cenario falha-no-alerta` monta o sistema com um canal de alertas que sempre falha (`CanalDeAlertasForaDoAr`). A conta de luz que estoura a Moradia é registrada normalmente, o saldo muda, e a auditoria mostra o lançamento seguido da linha de `FALHA`. O teste `test_reacao_que_falha_e_isolada_e_registrada` faz o mesmo nas duas configurações de armazenamento.

#### 5. O que no seu sistema precisa ser atômico? Está dentro de uma única operação?

**Precisa ser atômico, e está:**
- **O lançamento e o novo saldo da conta.** Criar um lançamento altera o saldo (regra do domínio), e as duas coisas são guardadas por repositórios diferentes. Na entrega 4 eram duas transações separadas, e isso estava nas limitações. Agora as duas gravações acontecem dentro de um `with transacao:`, e os repositórios SQLite compartilham a mesma `TransacaoSQLite`, que só faz `COMMIT` no bloco mais de fora.
- **Lançar as pendências do extrato:** todos os movimentos e o saldo final, juntos. Se a classificação de um item falhar no meio, os anteriores são desfeitos.

**Como sei que funciona:** `test_sqlite_lancamento_e_saldo_sao_gravados_juntos_ou_nada` usa um repositório de contas que falha no `atualizar`, simulando uma queda entre as duas gravações, e confere que o lançamento já inserido foi desfeito. Para confirmar que o teste pega o erro, tirei o `with self._transacao:` do caso de uso: o teste falhou. Também troquei a ordem para publicar o evento **antes** de guardar: 5 testes falharam, entre eles o do `BarramentoEspiao`, que relê o lançamento no momento em que recebe o evento.

**Não é atômico, de propósito:** o fato e as reações. O evento só sai **depois** do `COMMIT`, e cada reação acontece depois, separada. Se o alerta falha, o lançamento continua valendo. Evento serve para o que vem depois de um fato consumado; o que precisa acontecer junto fica na mesma transação, dentro do caso de uso.

**Limite consciente:** em memória não há o que desfazer (`TransacaoMemoria`). Se algo falhar no meio, o que já foi alterado nos objetos continua alterado. Quem garante o tudo-ou-nada é o SQLite.

#### 6. O que no seu sistema não está persistido? O que seria preciso para ele ser completo, e em que ponto valeria usar um ORM?

| Persistido em SQLite | Não persistido |
|---|---|
| Contas (bancárias e carteiras) | Cartões, faturas e as despesas no crédito |
| Receitas, despesas, gastos fixos, contas recorrentes e investimentos (com rendimento sem, poupança ou pré-fixado composto) | Estabelecimentos e endereços |
| A trilha de auditoria (inclusive as falhas) | Investimentos pós-fixados e pré-fixados com juros simples |
| | Os orçamentos: são configuração, passada na montagem (`ORCAMENTOS`, no cenário) |
| | Os eventos em si: fica só a linha da auditoria, não o evento |
| | A descrição da categoria; os extratos importados e os resultados da conciliação; a última conciliação do menu |

Os repositórios **recusam** o que não guardam (`LancamentoNaoPersistivelError`), nas duas implementações, em vez de guardar só uma parte.

**Para ficar completo:**
- tabelas para o cartão e as faturas (com competência e situação), e uma coluna para ligar a despesa no crédito à fatura;
- uma tabela de estabelecimentos;
- uma de orçamentos, com um `RepositorioOrcamento` e um caso de uso para definir o orçamento pelo menu;
- uma tabela própria para as taxas mensais do pós-fixado;
- trocar a descrição de origem que hoje fica no texto da observação (`"Conciliado automaticamente: ..."`) por uma coluna própria. A classificação por histórico depende desse prefixo, e isso é frágil.

**Quando valeria um ORM:** hoje são três tabelas, escritas à mão em um arquivo. Com as tabelas acima seriam sete ou oito, com duas hierarquias (lançamentos e formas de pagamento), chaves estrangeiras entre cartão, fatura e despesa, e o esquema mudando. Cada classe nova exigiria `INSERT`, `UPDATE`, `SELECT` e um mapeador à mão. Esse é o ponto em que um ORM (SQLAlchemy, com mapeamento imperativo, para o domínio não importar a biblioteca) e uma ferramenta de migração passariam a compensar. Ele seria mais um adaptador dos mesmos contratos de repositório, e a suíte de contrato rodaria nele também.

#### 7. Qual interface você escolheu (cenário, menu ou REST) e por quê? O que mudaria nas camadas internas se você trocasse por outra?

**Cenário fixo e menu de terminal.** O cenário de outubro serve para demonstrar e para provar a persistência: roda do começo ao fim sem ninguém digitar, e rodado duas vezes mostra que os dados e a auditoria ficaram. O cenário da falha mostra a reação falhando. O menu deixa a pessoa usar o sistema de verdade (cadastrar, lançar, conciliar, reclassificar). Os dois usam só a biblioteca padrão; uma API REST exigiria um framework e um servidor só para a demonstração.

**O que a interface precisou e os casos de uso não tinham:** duas consultas (`ListarLancamentosDoMes` e `ListarAuditoria`), para o menu não chamar repositório nenhum; a tradução dos erros para a linguagem do terminal; e um parâmetro `saida_alertas` na composição, para os alertas saírem pela mesma `saida` do menu (e o teste conseguir lê-los). Nenhum caso de uso precisou mudar para receber a interface.

**Se trocasse por REST:** domínio, aplicação e infraestrutura não mudariam. Mudaria a entrada (um `entrada/api.py` no lugar do menu) e quatro pontos de contato:
- os erros virariam códigos HTTP (`ContaNaoEncontradaError` → 404, `ValueError` → 422), a mesma tradução que o menu já faz;
- seria preciso um formato de resposta (DTO) para transformar `Lancamento` e `Conta` em JSON sem expor a estrutura interna;
- o `sqlite3` recusa usar uma conexão em outra *thread*, e um servidor web usa várias: a composição teria de abrir uma conexão por requisição;
- o sistema é de uma pessoa só. Com vários usuários, as contas precisariam pertencer a alguém, e isso **mudaria o domínio**.

#### 8. Se o sistema passasse a usar mensageria de verdade (uma fila externa), quais arquivos mudariam? Quais não?

**Mudariam:**
- um adaptador novo na infraestrutura (por exemplo `barramento_fila.py`), implementando a mesma porta `BarramentoEventos`: `publicar` serializa o evento e manda para a fila;
- um serializador dos eventos (`Decimal` e `date` não viram JSON sozinhos), também na infraestrutura;
- `composicao.py`, para escolher esse barramento, e um segundo ponto de montagem para o processo que consome a fila e chama os manipuladores (um *worker*);
- a política de falha: o `ao_falhar` de hoje registra e segue; com fila, a mensagem seria devolvida para nova tentativa ou para uma fila de mensagens mortas;
- os manipuladores precisariam ficar **idempotentes**, porque uma fila pode entregar a mesma mensagem duas vezes. A auditoria teria de reconhecer um evento já registrado (por um id do evento, que hoje não existe).

**Não mudariam:** os eventos (já carregam só ids e valores), os casos de uso (continuam chamando `publicar`), o domínio inteiro, os repositórios e a entrada.

A diferença que **muda o comportamento**: hoje o barramento é síncrono, e o alerta aparece antes de o `executar` voltar. Com fila, o alerta chegaria depois, e os testes de ponta a ponta que leem o alerta logo após registrar a despesa teriam de esperar a entrega.

#### 9. O que você mudaria, se começasse de novo?

1. **Criar um lançamento não deveria mexer no saldo.** Essa decisão da entrega 1 custou caro em todas as entregas seguintes: obrigou o `reconstituir()` (reler do banco sem debitar de novo), a verificação **antes** de criar uma despesa (para uma despesa recusada não deixar o saldo alterado) e a transação desta entrega. Se fosse hoje, a conta aplicaria o lançamento por um método explícito (`conta.registrar(lancamento)`), e criar o objeto não teria efeito colateral.
2. **Identidade desde o começo.** O `is` que quebrou a conciliação no SQLite (entrega 4) existia porque as entidades nasceram sem `id`.
3. **Categoria sem cadastro global.** O registro na classe é um estado escondido que todo teste precisa limpar. Seria um objeto de valor (comparado pelo nome normalizado) ou teria um repositório.
4. **Persistir a origem do movimento do extrato** numa coluna, em vez de um prefixo na observação.
5. **Escrever os testes de arquitetura na hora de criar as pastas**, como o curso propõe, e não depois de mover os arquivos.

### Padrão bônus: Chain of Responsibility

#### A dor é real?

Sim. Na entrega 4, o `LancarPendenciasDoExtrato` colocava **todo** movimento que só existia no extrato na categoria "A Classificar". No próprio cenário de outubro, os três movimentos lançados (farmácia, pagamento de fatura e tarifa) precisavam ser reclassificados à mão. E isso se repete todo mês: a tarifa do banco e o pagamento da fatura aparecem em todos os extratos.

A alternativa sem padrão seria uma escada de `if` dentro do caso de uso ("se a descrição tem TARIFA..., senão se tem FARMÁCIA..."). Cada regra nova abriria o caso de uso, e uma regra de negócio (como classificar) ficaria morando na camada de aplicação. Pior: a regra mais útil, "repita o que eu já decidi da última vez", precisa consultar o repositório, e a escada ficaria misturando consulta, texto e categoria provisória num método só.

**Depois do padrão:** cada critério é um elo. A corrente é `PorHistorico` → `PorPalavraChave` → `CategoriaProvisoria`, montada na raiz de composição. No cenário de outubro, com `--lancar-pendencias`, os três movimentos entram já classificados (Saúde, Cartão de Crédito e Tarifas Bancárias). E quando a pessoa discorda de uma regra fixa e reclassifica, a decisão dela passa a valer nos próximos extratos, mesmo depois de fechar o programa (`test_a_classificacao_que_voce_corrigiu_vale_no_proximo_extrato_mesmo_depois_de_reiniciar`). O caso de uso não sabe quais regras existem nem em que ordem.

#### A implementação está correta e testada?

Onze testes em `tests/dominio/test_classificacao.py`, mais os de caso de uso e um de ponta a ponta. Eles cobrem cada elo sozinho, a corrente repassando até alguém decidir, um elo espião que prova que **quem decide interrompe a corrente**, a mesma tarifa caindo em categorias diferentes conforme a ordem dos elos, e a corrente sem elo final falhando com mensagem clara.

#### O que você pesquisou?

- **GoF** (Gamma, Helm, Johnson e Vlissides, *Design Patterns*, 1994). A intenção do padrão: evitar acoplar quem envia um pedido a quem o trata, dando a mais de um objeto a chance de tratá-lo, e passar o pedido pela corrente até alguém tratar.
- **Refactoring.Guru**, página do Chain of Responsibility: a estrutura com um **manipulador base opcional**, que guarda a referência ao próximo e repassa por padrão; a vantagem de controlar a ordem e de acrescentar elos sem mexer no cliente; e a desvantagem: **"some requests may end up unhandled"** (alguns pedidos podem ficar sem tratamento). Também a diferença para o Decorator: os dois têm estrutura parecida, mas no Chain um elo pode **interromper** o fluxo, e no Decorator não.
- O **Capítulo 23** do curso, que sugere este padrão para a categorização automática e avisa que, em Python, uma lista de funções percorrida por um `for` costuma bastar.

**O que adaptei ao meu caso:**
1. **Manipulador base com Template Method:** `classificar` é o roteiro fixo (tenta e, se não souber, repassa), e cada elo só implementa `_tentar`. Assim nenhum elo repete o "se não sei, chame o próximo".
2. **A desvantagem apontada pela Refactoring.Guru virou regra:** a corrente sempre termina em `CategoriaProvisoria`, que decide qualquer coisa. Se alguém montar uma corrente sem ela, o resultado é um `LookupError` com uma mensagem dizendo isso, e não um movimento sem categoria.
3. **O resultado diz quem decidiu** (`Classificacao.regra`): a pessoa vê "Tarifas Bancárias (por palavra-chave)" e sabe se foi uma regra fixa ou a decisão dela mesma.
4. **A corrente mora no domínio, e a montagem na composição.** `PorHistorico` depende do contrato `RepositorioLancamento`, que também é do domínio.

**O custo:**
- Mais peças: uma classe base, três elos, um `dataclass` de resultado e uma função para montar a corrente, onde antes havia uma constante.
- Indireção: para saber por que um movimento caiu numa categoria, é preciso olhar a ordem da corrente na composição, não o caso de uso.
- **A ordem é um acoplamento escondido:** o histórico precisa vir antes das palavras-chave. Se alguém inverter, nada quebra na hora, só a classificação fica pior. O teste `test_a_ordem_da_corrente_decide_quem_vence` documenta isso.
- **Desempenho:** `PorHistorico` lê todos os lançamentos para cada item do extrato. Com um mês de dados é instantâneo; com anos, precisaria de uma consulta própria no repositório.
- **Fragilidade:** o histórico reconhece "o mesmo movimento do banco" pelo prefixo `"Conciliado automaticamente: "` na observação (pergunta 6).

#### Por que ele e não outro da lista?

- **Strategy** (já usado no projeto) escolhe **uma** alternativa, definida de antemão. Aqui não sei qual regra vai decidir: várias são tentadas em sequência, e a primeira que souber decide.
- **Decorator** embrulha uma operação e sempre deixa o fluxo seguir; aqui o elo que decide precisa **parar** a corrente.
- **Composite** só faria sentido se as categorias tivessem hierarquia (pergunta 2).
- **Uma lista de funções com um `for`**, como o Capítulo 23 sugere, também resolveria, e com menos código. Escolhi os objetos por três motivos: o `PorHistorico` tem uma dependência (o repositório), o resultado precisa dizer qual regra decidiu, e a garantia de que a corrente termina num elo que sempre decide fica no próprio desenho (`CategoriaProvisoria`). Reconheço que é uma escolha discutível: com só as palavras-chave, a lista de funções seria a melhor opção.

### Entrega 4

> Respostas escritas na entrega 4. A limitação da gravação em duas etapas (citada na pergunta 2 e nas limitações daquela entrega) foi resolvida na entrega final com a `Transacao`.

#### 1. Que consultas o seu repositório oferece além de `obter` e `listar`? Por que elas fazem parte do contrato?

`RepositorioLancamento` oferece `listar_por_periodo(inicio, fim)` e `listar_da_conta(conta_id, inicio, fim)`.

- **`listar_por_periodo`** é o que o fechamento do mês precisa (`GerarRelatorioMensal`).
- **`listar_da_conta`** é o que a conciliação precisa: um extrato é sempre de **uma conta** e de **um período**.

Elas fazem parte do contrato porque falam a linguagem do domínio ("os lançamentos de outubro", "os lançamentos da conta Nubank em outubro"), e não a linguagem do banco. E porque, no SQLite, a consulta vira um `WHERE` com índice, em vez de carregar todos os lançamentos e filtrar em Python.

A mais difícil de decidir foi `listar_da_conta`. Daria para o caso de uso chamar `listar_por_periodo` e filtrar pela conta. Mas "os lançamentos de uma conta num período" é exatamente a definição do que se concilia, e deixar esse filtro no caso de uso faria cada implementação devolver dados demais.

O contrato também tem duas verificações que não são consultas, `verificar_forma_pagamento` e `verificar_rendimento`. Elas dizem, antes de criar um lançamento, se ele poderia ser guardado (ver a pergunta 2).

#### 2. O que você decidiu não persistir nesta etapa e por quê?

- **Cartões de crédito, faturas e as despesas no crédito.** Guardar isso exige tabelas para o cartão e para as faturas, com competência e situação (paga ou em aberto). A conciliação ainda sabe lidar com faturas pagas (domínio), mas o caso de uso não tem de onde tirá-las. Por isso, na demonstração, o "Pagamento de fatura" aparece como pendente no extrato.
- **Estabelecimentos** (e seus endereços): exigiriam outra tabela e um repositório próprio.
- **Investimentos pós-fixados** (a lista de taxas mensais do índice) e **pré-fixados com juros simples**: só sem rendimento, poupança e pré-fixado com juros compostos são guardados, com o tipo e a taxa.
- **A descrição da categoria**: só o nome é guardado.
- **Os extratos importados e os resultados da conciliação**: o arquivo do banco é a fonte, e a conciliação é recalculada a cada vez.

A decisão mais importante foi **como** não persistir: os dois repositórios **recusam** esses lançamentos (`LancamentoNaoPersistivelError`) em vez de guardar só uma parte. Como a regra está no contrato, a versão em memória recusa igual à do SQLite. Se a memória aceitasse e o SQLite perdesse em silêncio, o mesmo programa teria resultados diferentes conforme o armazenamento.

#### 3. Houve algum teste que passava em memória e falhou no SQLite? O que isso revelou?

**Sim, mas não na suíte de contrato.** A suíte de contrato passou inteira no SQLite já na primeira execução. Desconfiei e quebrei o repositório SQLite de propósito em três pontos (o filtro por conta, a forma de pagamento e o saldo no `UPDATE`); a suíte pegou os três. Ela passou de primeira porque duas decisões difíceis já tinham sido tomadas antes: a recusa do que não é guardado ficou no contrato, e o `reconstituir()` existia antes do SQLite.

A falha apareceu ao rodar o `main.py` com SQLite: a conciliação não conciliou **nada** (0 de 9), embora o saldo estivesse sendo guardado certo. Os testes dos casos de uso, que rodam nas duas configurações, confirmaram: **3 falhas, todas só no SQLite, todas na conciliação**.

A causa estava no **domínio**, não no repositório. O `ConciliadorBancario` escolhia os lançamentos da conta com `l.conta is self.conta`, ou seja, comparava o **endereço do objeto**. Em memória, o repositório devolve sempre o mesmo objeto, e funcionava. No SQLite, cada leitura cria uma `Conta` nova para a mesma conta, e o `is` nunca era verdadeiro. O mesmo padrão estava em mais três lugares: `sincronizar_faturas`, `Conta.transferir` e `CartaoCredito.validar_conta`.

A correção foi o domínio dizer o que é "a mesma conta": `Conta.e_a_mesma_conta_que(outra)`, que compara pelo `id`.

O que isso revelou: devolver um objeto novo a cada leitura é parte do comportamento esperado de um repositório, e todo código que dependia da identidade do objeto na memória estava errado sem saber. A mesma diferença aparece no `atualizar`: em memória, esquecer de atualizar a conta "funciona" por acaso, porque o objeto guardado é o mesmo. Isso ficou registrado em `test_mudanca_sem_atualizar_nao_e_guardada` e no seu contraponto em memória.

#### 4. Quantas violações de dependência seu teste de arquitetura encontrou na primeira vez? Como você as resolveu?

O teste foi escrito logo depois de mover os arquivos para as pastas, antes de qualquer outra mudança. Encontrou **3 violações**, todas no `aplicacao/servicos.py` (o `ServicoImportacao` da entrega 3): ele importava `CriadorLeitor`, `CriadorImportador` (com o enum `Banco`) e `ExportadorRelatorio` da infraestrutura.

O curioso é que o serviço já recebia esses objetos por injeção desde a entrega 3 e nunca os criava. Os imports existiam só para as anotações de tipo, e mesmo assim prendiam a aplicação às classes concretas.

A resolução seguiu o princípio de que a abstração pertence a quem a usa:
- os contratos `Leitor`, `FabricaLeitor`, `Importador`, `FabricaImportador` e `Exportador` foram para `aplicacao/portas.py`, e a infraestrutura passou a depender deles;
- `Banco` e `ItemExtrato`, que estavam escondidos na infraestrutura e no conciliador, foram para `dominio/extrato.py`: são conceitos do negócio, usados por todas as camadas;
- o `ServicoImportacao` deixou de existir e foi dividido em casos de uso.

#### 5. Se amanhã você quisesse trocar o SQLite por um ORM, quais arquivos mudariam? Quais não?

**Mudariam:**
- um arquivo novo na infraestrutura (por exemplo `repositorios_orm.py`, com os modelos do ORM e a tradução para os objetos do domínio), no lugar de `repositorios_sqlite.py`;
- `financeiro/composicao.py`, para oferecer a nova opção de armazenamento;
- `requirements.txt`, com a dependência do ORM;
- `tests/infraestrutura/conftest.py`, para acrescentar a nova implementação à lista; a **suíte de contrato não muda** e passa a rodar nela também.

**Não mudariam:** todo o `dominio/` (inclusive os contratos dos repositórios), todo o `aplicacao/` (casos de uso e portas), os leitores, importadores e exportadores, o `main.py`, e os testes de domínio, de aplicação e de arquitetura.

A condição é o ORM ficar **dentro** do repositório: os modelos do ORM seriam classes da infraestrutura, traduzidas para `Conta` e `Lancamento`. Se as próprias classes do domínio virassem modelos do ORM, o domínio passaria a importar o ORM e a troca deixaria de ser local. O teste de arquitetura pegaria isso, se a biblioteca fosse acrescentada à lista de proibidas do domínio.

### Entrega 3

> Respostas escritas na entrega 3. Na entrega 4, o `ServicoImportacao` foi dividido em casos de uso e a raiz de composição passou para `financeiro/composicao.py`; as ideias continuam valendo, e os testes citados abaixo já estão com os nomes atuais.

#### 1. Em cada caso (leitor, importador, exportador), você usou Simple Factory ou Factory Method? O que te fez escolher?

- **Leitor → Simple Factory (`CriadorLeitor`).** A escolha depende de um **dado** simples, a extensão do arquivo. Um único ponto de decisão resolve, e não há nenhum comportamento que varie em quem cria: só o objeto criado muda.
- **Importador → Simple Factory (`CriadorImportador`).** Mesmo raciocínio: a escolha depende de um dado, o banco da conta (`Banco`). Um banco novo é uma classe nova mais uma linha no dicionário da factory.
- **Exportador → Factory Method (`ExportadorRelatorio.criar_documento()`).** Aqui quem cria já é uma **família de classes**: cada formato precisa de um exportador próprio, e o exportador tem um fluxo comum (o roteiro do relatório em `gerar()`) que usa o produto criado. O factory method deixa o roteiro na classe base e a escolha do documento em cada subclasse, como o `Expedidor` do e-commerce com `criar_entrega()`. Uma Simple Factory com um enum de formatos também funcionaria, mas concentraria num `if` decisões que hoje ficam cada uma no seu formato.

Uma decisão relacionada: **leitor e importador são separados.** O enunciado descreve o leitor devolvendo "uma lista de lançamentos". Aqui o leitor devolve registros de texto e o importador é quem cria os `ItemExtrato`. O motivo é que formato e banco variam de forma independente: o Nubank fornece CSV e JSON com os mesmos campos, e o mesmo `LeitorCSV` serviria para qualquer banco. Juntar as duas coisas obrigaria a ter uma classe por combinação (Nubank-CSV, Nubank-JSON, BB-OFX...).

#### 2. Nos seus serviços, o que é injetado e o que ainda é criado internamente? Por quê?

- **Injetados no `ServicoImportacao`:** `CriadorLeitor`, `CriadorImportador` e `ExportadorRelatorio`. São colaboradores sem estado ligado a uma operação específica, reaproveitáveis em todas as chamadas, e são justamente as peças que fazem sentido trocar (outro formato de relatório, um leitor falso nos testes).
- **Criados dentro do serviço, a cada chamada:** `ConciliadorBancario` e `RelatorioExtrato`. Eles não são serviços, e sim objetos de trabalho: dependem dos dados daquela chamada (a conta, o extrato, o fechamento do mês) e são descartados no fim. Injetá-los exigiria criá-los antes de saber esses dados.
- **Leitor e importador concretos** também são criados a cada chamada, mas **pelas factories injetadas**, e não pelo serviço: o serviço nunca escreve `LeitorCSV()` nem `ImportadorNubank()`.

#### 3. Onde está sua raiz de composição? Que colaborador você conseguiria substituir hoje sem editar nenhum serviço?

A raiz de composição era `montar_aplicacao()`, em `financeiro/app.py` (hoje em `financeiro/composicao.py`): é o único lugar do código que conhece as classes concretas usadas pelo serviço.

Hoje é possível substituir, sem editar o `ServicoImportacao`:
- **O exportador:** basta passar outro formato a `montar_aplicacao()` (`"csv"`, `"html"` ou `"md"`), ou qualquer subclasse nova de `ExportadorRelatorio`.
- **O criador de leitores:** nos testes, uma `FabricaLeitorFake` devolve um `LeitorFake` que nem abre arquivo (`test_importar_extrato_com_leitor_fake_dispensa_arquivo`).
- **O exportador por um espião:** `test_gerar_relatorio_mensal_usa_so_os_lancamentos_do_mes` usa um `ExportadorEspiao` que só registra o relatório recebido.
- **O criador de importadores:** qualquer objeto com o método `criar(banco)`.

O que ficou mais fácil de testar: o fluxo inteiro do serviço é testado sem ler arquivos e sem gravar nada no disco.

### Entrega 2

#### 1. Suas estratégias de rendimento, juros e correção monetária são interfaces separadas ou a mesma interface reaproveitada? Por quê?

**São três interfaces separadas, mas o rendimento reaproveita os juros por composição.**

- **Juros** é o cálculo mais básico: um capital, uma taxa fixa e um número de períodos. `EstrategiaJuros` responde só isso.
- **Rendimento** é um conceito diferente: depende do produto de investimento, não de uma taxa solta. Por isso tem a sua própria interface (`EstrategiaRendimento`). Mas poupança e pré-fixado **são**, no fundo, juros compostos com uma taxa fixa, então em vez de reescrever a fórmula eles guardam uma `EstrategiaJuros` e delegam o cálculo a ela, como o `Cupom` reaproveita a `EstrategiaDesconto`. Já o pós-fixado não cabe em `EstrategiaJuros`, porque a taxa muda todo mês. Se rendimento e juros fossem a mesma interface, o pós-fixado seria um encaixe forçado.
- **Correção monetária** também é separada: a entrada não é uma taxa, é uma **série de variações mensais** de um índice, e o resultado não é "quanto rendeu", é "quanto vale esse dinheiro hoje".

#### 2. Onde a estratégia escolhida é guardada: passada por parâmetro, ou como atributo de outra entidade? Por quê?

Depende da estratégia, e a regra usada foi: **se a regra faz parte do que a entidade é, vira atributo; se é uma escolha do momento do cálculo, vai por parâmetro.**

- **Rendimento → atributo do `Investimento`.** A regra de rendimento é combinada no dia da aplicação e vale até o vencimento. Um CDB pré-fixado não vira poupança no meio do caminho. É o mesmo raciocínio do `Cupom` guardado no `Pedido`.
- **Forma de pagamento → atributo da `Despesa`.** A forma é decidida no momento da compra e faz parte do registro: uma compra feita no crédito continua sendo uma compra no crédito.
- **Juros → parâmetro de `ContaRecorrente.calcular_juros_atraso()`.** A regra de juros de atraso depende do contrato de cada conta e é usada só no momento de calcular.
- **Correção monetária → parâmetro de `Investimento.ganho_real()`.** É uma escolha de análise: o mesmo investimento pode ser comparado com o IPCA e depois com o INPC.

#### 3. Que novo tipo de regra você conseguiria adicionar hoje sem editar nenhuma classe já existente?

- **Um novo rendimento** (ex.: LCI com taxa diferenciada): basta criar uma classe que implemente `EstrategiaRendimento`. O teste `test_nova_estrategia_funciona_sem_editar_investimento` faz exatamente isso.
- **Um novo índice de inflação** (ex.: IGP-M): nem precisa de classe nova, é só uma nova instância: `CorrecaoIndiceAcumulado("IGP-M", variacoes)`.
- **Um novo cálculo de juros** (ex.: juros com carência): uma nova `EstrategiaJuros`, que já funcionaria nos juros de atraso e dentro do rendimento pré-fixado.
- **Uma nova forma de pagamento** (ex.: vale-refeição, que só pode sair de uma conta específica): uma nova `FormaPagamento`, sem tocar na `Despesa`.

#### 4. Por que a forma de pagamento virou uma Strategy?

Porque as formas de pagamento têm **comportamentos diferentes** com o dinheiro, e não apenas nomes diferentes: dinheiro, Pix e débito tiram o valor do saldo na hora; o cartão de crédito não mexe no saldo, consome o limite e joga a compra numa fatura.

Dinheiro, Pix, débito e transferência têm o **mesmo** efeito (débito imediato) e diferem só na regra de validação da conta. Por isso o débito imediato ficou como comportamento padrão na classe base, e só o `CartaoCredito` sobrescreve `processar`. A variação real de comportamento está no crédito.

## 29. Limitações Conhecidas

Pontos que ficaram fora desta entrega de forma consciente:

- **O que não é persistido:** cartões, faturas, estabelecimentos, alguns tipos de rendimento e os orçamentos (ver a pergunta 6 da Entrega Final). As despesas no crédito ainda funcionam em memória, no domínio, mas não podem ser registradas pelos casos de uso.
- **Transação só no SQLite:** em memória, uma falha no meio de um caso de uso não desfaz o que já foi alterado.
- **Falhas de reação sem aviso nem nova tentativa:** ficam na auditoria e no log, mas ninguém é avisado, e os manipuladores não são idempotentes (ver a pergunta 4 da Entrega Final).
- **Alerta de orçamento sem memória:** o aviso sai para a despesa que cruza o limite, calculado com a soma do mês naquele momento. O sistema não guarda que já avisou: reclassificar uma despesa para fora da categoria e depois de volta faz o aviso sair de novo.
- **Classificação por histórico pelo texto da observação:** o "mesmo movimento do banco" é reconhecido pelo prefixo `"Conciliado automaticamente: "`; uma coluna própria seria mais segura.
- **Classificações discutíveis:** o `RelatorioExtrato` ficou na aplicação, porque monta uma visão para quem lê o relatório (inclusive o texto do extrato), embora faça cálculos (gastos por categoria). O `ConciliadorBancario` ficou no domínio, embora crie lançamentos (`gerar_lancamento_sugerido`), porque as regras de pareamento são regras do negócio.

- **Poupança simplificada:** usa uma taxa mensal fixa (0,5% por padrão). A regra real usa TR e muda conforme a Selic.
- **Correção pela Selic:** as taxas mensais são somadas, seguindo a prática da Receita Federal para restituições. As fontes consultadas confirmam a Selic acumulada mensalmente e o acréscimo de 1%, mas não detalham se a acumulação é soma ou capitalização.
- **Banco informado, não detectado:** o importador é escolhido pelo banco informado na chamada; o sistema não tenta descobrir o banco pelo conteúdo do arquivo. Um arquivo do banco errado gera erro claro, mas não é redirecionado automaticamente.
- **Layouts de extrato simplificados:** os arquivos de exemplo são fictícios, e o leitor de OFX trata o formato 1.x de forma simplificada (por expressões regulares).
- **Conciliação por valor exato:** a tolerância é só de datas; um mesmo pagamento com centavos de diferença (tarifa embutida, por exemplo) fica pendente nos dois lados.
- **Saldo da conta x fechamento:** pelo regime de competência, a compra no crédito entra no fechamento do mês da compra, mas o dinheiro só sai da conta quando a fatura é paga. Por isso o saldo da conta e o resultado do fechamento não precisam coincidir no mesmo mês.
- **Efeito colateral no construtor:** criar um `Lancamento` já altera o saldo da `Conta`.
- **Registro global de categorias:** `Categoria` guarda as categorias cadastradas num atributo de classe; os testes precisam limpar esse registro com `limpar_cadastros()`. Com os repositórios, a categoria poderia ganhar um repositório próprio no lugar desse registro.
- **Investimento sem resgate:** a aplicação tira o dinheiro da conta, mas o resgate ainda não foi modelado.
