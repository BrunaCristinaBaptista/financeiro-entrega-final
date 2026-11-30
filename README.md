# Sistema de Gestão Financeira Pessoal (POO II)

## Entrega 4 — Repositórios, persistência e camadas (DATA_DA_ENTREGA)

Nesta entrega os dados passaram a **sobreviver ao programa** e o código foi organizado em **três camadas**:

- **Identidade:** `Conta` e `Lancamento` ganharam `id`, atribuído uma única vez por quem os guarda.
- **Repositórios:** `RepositorioConta` e `RepositorioLancamento` são contratos do **domínio**, com consultas na linguagem do negócio (`listar_por_periodo`, `listar_da_conta`). Há duas implementações na **infraestrutura**, em memória e em **SQLite**, e as duas passam pela **mesma suíte de contrato**.
- **Reconstituir não é criar:** criar um lançamento credita ou debita a conta. Reler um lançamento do banco não pode movimentar dinheiro de novo, por isso existe `Lancamento.reconstituir(...)`.
- **Casos de uso:** o `ServicoImportacao` da entrega 3 foi dividido em uma classe por intenção (`RegistrarDespesa`, `ConciliarExtrato`, `GerarRelatorioMensal`...), cada uma com só os colaboradores que usa.
- **Inversão de dependências:** os contratos de leitor, importador e exportador passaram para a aplicação (`aplicacao/portas.py`); a infraestrutura depende deles, nunca o contrário.
- **Raiz de composição** (`financeiro/composicao.py`) com duas configurações de armazenamento (memória ou SQLite), e **testes de arquitetura** que verificam a regra de dependência.

```
financeiro/
├── composicao.py          # raiz de composição (fora das camadas)
├── dominio/               # o que o negócio é: entidades, regras, estratégias, contratos dos repositórios
├── aplicacao/             # o que o sistema faz: casos de uso, portas (contratos de saída), relatório
│   └── casos_de_uso/
└── infraestrutura/        # como fala com o mundo: leitores, importadores, exportação, repositórios
main.py                    # interface: cenário fixo de outubro/2026 (fora das camadas)
```

### Como executar

A pasta `dados/` tem extratos de exemplo (fictícios) de outubro/2026: Nubank em CSV e JSON, e Banco do Brasil em OFX.

```bash
python main.py                          # SQLite em financeiro.db, relatório HTML em saida/
python main.py                          # de novo: os dados já estão no banco, nada é cadastrado outra vez
python main.py --lancar-pendencias      # lança o que só estava no extrato, como "A Classificar"
python main.py                          # de novo: agora tudo do extrato está conciliado
python main.py --armazenamento memoria  # nada é guardado: toda execução começa do zero
python main.py --formato md             # relatório em Markdown (ou csv)
```

Na primeira execução: saldo de R$ 3.844,80, **6 movimentos conciliados** (inclusive um Pix que compensou um dia depois), **3 no extrato e não lançados** (farmácia, pagamento de fatura e tarifa) e **1 lançado e não encontrado no banco** (uma venda ainda não paga). Para começar do zero, apague o arquivo `financeiro.db`.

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

### Diagramas de classes

O sistema está dividido em diagramas pequenos, um por assunto, para caberem na tela e na impressão. Os três primeiros são os novos desta entrega. Cada área tem uma cor, e uma classe com **borda tracejada** é detalhada em outro diagrama (aparece só para mostrar a ligação). Os números em vermelho são a **multiplicidade**: `1` (exatamente um), `0..1` (um ou nenhum), `*` (vários).

<p align="center"><img src="docs/diagramas/0_legenda.svg" alt="Legenda dos tipos de relacionamento" width="484"></p>

#### 14. Camadas e regra de dependência

A visão geral da entrega 4: as dependências apontam para dentro. O domínio não conhece ninguém; a aplicação conhece o domínio; a infraestrutura implementa os contratos das duas. A raiz de composição e o `main.py` ficam fora das camadas.

<p align="center"><img src="docs/diagramas/14_camadas.svg" alt="14. Camadas e regra de dependência" width="640"></p>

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
mkdir -p financeiro/dominio financeiro/aplicacao/casos_de_uso financeiro/infraestrutura dados
mkdir -p tests/dominio tests/aplicacao tests/infraestrutura
touch financeiro/{dominio,aplicacao,aplicacao/casos_de_uso,infraestrutura}/__init__.py
touch tests/{dominio,aplicacao,infraestrutura}/__init__.py
```

Os testes seguem as mesmas pastas das camadas (`tests/dominio`, `tests/aplicacao`, `tests/infraestrutura`).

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
    | `RegistrarReceita`, `RegistrarDespesa`, `AplicarInvestimento` | `RepositorioConta`, `RepositorioLancamento` |
    | `ReclassificarLancamento` | `RepositorioLancamento` |
    | `ImportarExtrato` | `FabricaLeitor`, `FabricaImportador` |
    | `ConciliarExtrato` | `ImportarExtrato`, `RepositorioConta`, `RepositorioLancamento` |
    | `LancarPendenciasDoExtrato` | `RepositorioConta`, `RepositorioLancamento` |
    | `GerarRelatorioMensal` | `RepositorioLancamento`, `Exportador` |

3. **O saldo novo é guardado junto:** criar um lançamento altera o saldo da conta (regra do domínio), então `RegistrarReceita`, `RegistrarDespesa`, `AplicarInvestimento` e `LancarPendenciasDoExtrato` atualizam também a conta.
4. **`ConciliarExtrato`** reaproveita `ImportarExtrato` em vez de receber as duas fábricas: conciliar pressupõe importar, e a forma de importar continua num lugar só. Ele consulta `listar_da_conta` e recusa carteira física (não tem extrato).
5. **`LancarPendenciasDoExtrato`** registra o que só estava no extrato na categoria provisória "A Classificar", para depois ser corrigido com `ReclassificarLancamento`.
6. **`GerarRelatorioMensal`** monta o `Fechamento` com `listar_por_periodo` e entrega o `RelatorioExtrato` ao exportador.
7. **Portas (`aplicacao/portas.py`):** os contratos que a aplicação exige do mundo externo, escritos por ela. `Leitor` e `Importador` são `ABC` (a infraestrutura herda deles); `FabricaLeitor`, `FabricaImportador` e `Exportador` são `Protocol` (a aplicação só descreve o formato; um dublê de teste serve sem herança).

**Arquivo:** [`financeiro/aplicacao/portas.py`](financeiro/aplicacao/portas.py)

**Arquivo:** [`financeiro/aplicacao/casos_de_uso/contas.py`](financeiro/aplicacao/casos_de_uso/contas.py)

**Arquivo:** [`financeiro/aplicacao/casos_de_uso/lancamentos.py`](financeiro/aplicacao/casos_de_uso/lancamentos.py)

**Arquivo:** [`financeiro/aplicacao/casos_de_uso/extrato.py`](financeiro/aplicacao/casos_de_uso/extrato.py)

**Arquivo:** [`financeiro/aplicacao/casos_de_uso/relatorio_mensal.py`](financeiro/aplicacao/casos_de_uso/relatorio_mensal.py)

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

**Arquivo:** [`tests/aplicacao/test_casos_de_uso.py`](tests/aplicacao/test_casos_de_uso.py)

## 20. Módulo Raiz de Composição e Ponto de Entrada

### Regras de Negócio da Composição

1. **`montar_aplicacao(armazenamento, caminho_banco, formato_relatorio)`** (`financeiro/composicao.py`) é o único lugar que conhece as três camadas e escolhe as peças concretas. Fica fora das camadas porque precisa enxergar todas.
2. **Duas configurações de armazenamento:** `"memoria"` ou `"sqlite"` (com `caminho_banco`: `":memory:"` ou um arquivo). Trocar uma pela outra muda só a montagem.
3. **Devolve uma `Aplicacao`**, um objeto com os casos de uso prontos. Quem está de fora (o `main.py`, os testes) só vê isso. `fechar()` libera a conexão com o banco.
4. **Configuração desconhecida** (armazenamento ou formato de relatório) dispara `ValueError` listando as opções.
5. **`main.py`** fica na raiz do projeto, fora das camadas, e só chama casos de uso. Na primeira execução cadastra o cenário de outubro/2026; nas seguintes, encontra os dados no banco.

**Arquivo:** [`financeiro/composicao.py`](financeiro/composicao.py)

**Arquivo:** [`main.py`](main.py)

### Descrições dos Testes da Composição

- `test_aplicacao_montada_executa_o_fluxo_completo`: Teste parametrizado (memória e SQLite) com o cenário inteiro do `main.py`.
- `test_com_sqlite_em_arquivo_os_dados_sobrevivem_a_uma_nova_montagem` / `test_em_memoria_uma_nova_montagem_comeca_vazia`: A diferença entre as duas configurações.
- `test_configuracao_desconhecida_e_recusada`.
- `test_main_rodado_duas_vezes_nao_cadastra_de_novo` / `test_main_com_lancar_pendencias_concilia_tudo_na_execucao_seguinte`: Rodar o programa duas vezes, com arquivo real.

**Arquivo:** [`tests/test_composicao.py`](tests/test_composicao.py)

## 21. Testes de Arquitetura

### Regras Verificadas

Os testes leem o código com `ast`, sem importar nada, e conferem quem importa quem:

1. `test_dominio_nao_conhece_as_outras_camadas`: o domínio não importa aplicação, infraestrutura nem a raiz de composição.
2. `test_aplicacao_nao_conhece_a_infraestrutura`: a aplicação não importa infraestrutura nem a raiz de composição.
3. `test_infraestrutura_nao_conhece_a_raiz_de_composicao`.
4. `test_dominio_e_aplicacao_nao_falam_com_banco_nem_com_arquivos`: domínio e aplicação não importam `sqlite3`, `csv` nem `json`.
5. `test_nao_ha_modulos_soltos_alem_da_raiz_de_composicao`: todo arquivo do pacote mora numa das três camadas; só `composicao.py` fica de fora.

**Arquivo:** [`tests/test_arquitetura.py`](tests/test_arquitetura.py)

## 22. Validação Geral

Para verificar a integridade da suíte de testes com todas as novas classes:

```bash
pytest -v
```

Para rodar só uma camada, ou só a suíte de contrato dos repositórios:

```bash
pytest tests/dominio
pytest tests/infraestrutura/test_contrato_repositorios.py -v
```

Para mostrar a persistência, rode o programa duas vezes:

```bash
python main.py
python main.py
```

## 23. Decisões de Projeto

### Entrega 4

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

## 24. Limitações Conhecidas

Pontos que ficaram fora desta entrega de forma consciente:

- **Gravação em duas etapas:** registrar um lançamento grava o lançamento e depois a conta, em duas transações separadas do SQLite. Se o programa parar entre as duas, o lançamento fica guardado sem o saldo novo. Juntar as duas numa transação só exigiria que os repositórios compartilhassem a transação (uma "unidade de trabalho"), o que ficou para depois.
- **O que não é persistido:** cartões, faturas, estabelecimentos e alguns tipos de rendimento (ver a pergunta 2 da Entrega 4). As despesas no crédito ainda funcionam em memória, no domínio, mas não podem ser registradas pelos casos de uso.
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
