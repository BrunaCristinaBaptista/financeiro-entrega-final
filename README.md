# Sistema de Gestão Financeira Pessoal (POO II)

## Entrega 3 — Criando objetos: Factory e Injeção de Dependências (DATA_DA_ENTREGA)

Nesta entrega o sistema passou a **ler extratos bancários** em vários formatos, **importá-los** de bancos diferentes, **conciliá-los** com os lançamentos e **exportar o relatório** do mês. Cada parte usa o padrão de criação adequado ao tipo de decisão:

| O que é criado | Quem decide | Padrão | Por quê |
|---|---|---|---|
| Leitor de arquivo (`LeitorCSV`, `LeitorJSON`, `LeitorOFX`) | `CriadorLeitor`, pela extensão do arquivo | **Simple Factory** | A decisão é um dado simples (a extensão) |
| Importador (`ImportadorNubank`, `ImportadorBancoDoBrasil`) | `CriadorImportador`, pelo banco (`Banco`) | **Simple Factory** | A decisão é um dado simples (o banco da conta) |
| Documento do relatório (`DocumentoCSV`, `DocumentoHTML`, `DocumentoMarkdown`) | Cada `ExportadorRelatorio` concreto, em `criar_documento()` | **Factory Method** | Quem cria é uma família de classes; cada formato monta o documento de um jeito diferente |
| O grafo inteiro de objetos | `montar_aplicacao()`, em `financeiro/app.py` | **Injeção de Dependências** + raiz de composição | O `ServicoImportacao` recebe tudo pronto e não conhece as classes concretas |

A **conciliação bancária** foi revista, como planejado na entrega anterior: agora ela confere os dois lados (o que está no banco e não foi lançado, e o que foi lançado e não aconteceu no banco), devolve um `ResultadoConciliacao` em vez de um dicionário, aceita uma tolerância de dias e trata corretamente compras no crédito (que não aparecem no extrato) e faturas pagas (que aparecem).

As estratégias da Entrega 2 (rendimento, juros, correção monetária e forma de pagamento) e os valores em `Decimal` continuam iguais.

### Como executar a demonstração

A pasta `dados/` tem extratos de exemplo (fictícios) de outubro/2026: Nubank em CSV e JSON, e Banco do Brasil em OFX. A demonstração monta um mês de lançamentos, concilia com o extrato do Nubank e grava o relatório em `saida/`:

```bash
python -m financeiro.app          # relatório em HTML
python -m financeiro.app md       # ou csv
```

O resultado esperado: 7 movimentos conciliados (inclusive a fatura de setembro paga em outubro e um Pix que compensou um dia depois), 2 movimentos que estão no extrato e não foram lançados (farmácia e tarifa) e 1 lançamento que não apareceu no banco (uma venda ainda não paga).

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
- **Agregação (`ServicoImportacao` ◇→ `CriadorLeitor`, `CriadorImportador`, `ExportadorRelatorio`):** Os colaboradores são injetados pelo construtor e existem independentemente do serviço.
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
    - `Importador` ← `ImportadorNubank`, `ImportadorBancoDoBrasil`
    - `ExportadorRelatorio` ← `ExportadorCSV`, `ExportadorHTML`, `ExportadorMarkdown`
    - `Documento` ← `DocumentoCSV`, `DocumentoHTML`, `DocumentoMarkdown`

### Diagramas de classes

O sistema está dividido em diagramas pequenos, um por assunto, para caberem na tela e na impressão. Cada área tem uma cor, e uma classe com **borda tracejada** é detalhada em outro diagrama (aparece só para mostrar a ligação). Os números em vermelho são a **multiplicidade**: `1` (exatamente um), `0..1` (um ou nenhum), `*` (vários). Os diagramas 8 a 12 são os que mudaram ou surgiram nesta entrega.

<p align="center"><img src="docs/diagramas/0_legenda.svg" alt="Legenda dos tipos de relacionamento" width="484"></p>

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

Cada leitor entende um formato de arquivo; o `CriadorLeitor` escolhe pela extensão.

<p align="center"><img src="docs/diagramas/9_leitores.svg" alt="9. Leitores de extrato (Simple Factory)" width="623"></p>

#### 10. Importadores por banco (Simple Factory)

Cada importador entende o layout de um banco e cria os `ItemExtrato`; o `CriadorImportador` escolhe pelo banco.

<p align="center"><img src="docs/diagramas/10_importadores.svg" alt="10. Importadores por banco (Simple Factory)" width="640"></p>

#### 11. Exportação do relatório (Factory Method)

Cada exportador concreto decide qual documento criar (`criar_documento()`); o roteiro do relatório (`gerar()`) é o mesmo para todos.

<p align="center"><img src="docs/diagramas/11_exportacao.svg" alt="11. Exportação do relatório (Factory Method)" width="640"></p>

#### 12. Serviço e raiz de composição (Injeção de Dependências)

O `ServicoImportacao` recebe seus colaboradores prontos; quem escolhe as classes concretas é a raiz de composição.

<p align="center"><img src="docs/diagramas/12_servico.svg" alt="12. Serviço e raiz de composição (Injeção de Dependências)" width="640"></p>

> Os diagramas são gerados por `docs/diagramas/gerar.py` com o [Graphviz](https://graphviz.org/). Para alterar um diagrama, edite o script e rode `python docs/diagramas/gerar.py docs/diagramas` (é preciso ter o Graphviz instalado).

## 1. Primeiros Passos e Ambiente

```bash
mkdir -p financeiro tests
python3 -m venv .venv
source .venv/bin/activate
pip install pytest
pip freeze > requirements.txt
touch financeiro/__init__.py tests/__init__.py
mkdir -p financeiro/importacao dados
touch financeiro/importacao/__init__.py
```

## 2. Módulo Categoria

### Regras de Negócio de Categoria

1. **Identificação obrigatória:** Toda categoria exige um nome preenchido. Textos vazios ou formados apenas por espaços em branco disparam `ValueError`.
2. **Sanitização de bordas:** Espaços residuais no início e no final de `nome` e `descricao` são removidos via `.strip()`.
3. **Descrição facultativa:** O campo `descricao` é opcional; quando não informado, assume `None`.
4. **Normalização sem acentos e caixa baixa (Anti-duplicação):** Variações gráficas de acento (como `"Alimentação"` e `"alimentacao"`) e maiúsculas/minúsculas são tratadas como o mesmo nome via normalização Unicode NFKD.
5. **Criação estrita (`criar`):** Método de cadastro manual que levanta `ValueError` se o nome já estiver registrado no sistema.
6. **Criação tolerante/idempotente (`criar_ou_obter`):** Retorna a instância já existente caso o nome coincida, ou cadastra uma nova caso ainda não exista.

**Arquivo:** [`financeiro/categoria.py`](financeiro/categoria.py)

### Descrições dos Testes Unitários de Categoria

- `test_cria_categoria_com_nome`: Garante que a instanciação direta via `__init__` atribui o nome correto ao atributo `nome`.
- `test_criar_categoria_com_sucesso_apenas_nome`: Verifica se o campo `descricao` fica como `None` quando omitido.
- `test_criar_categoria_com_nome_e_descricao`: Garante o armazenamento conjunto de nome e descrição customizada.
- `test_erro_ao_criar_categoria_com_nome_vazio`: Valida que nomes compostos apenas por espaços disparam `ValueError`.
- `test_impede_duplicacao_com_mesmo_nome_ou_acentos`: Valida a regra restrita do método `criar`, garantindo erro ao tentar cadastrar categorias com o mesmo nome ou variações com/sem acento.
- `test_criar_ou_obter_reaproveita_instancia`: Garante que o método `criar_ou_obter` reaproveita a mesma referência em memória ao receber grafias equivalentes, mantendo o nome original.

**Arquivo:** [`tests/test_categoria.py`](tests/test_categoria.py)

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

**Arquivo:** [`financeiro/endereco.py`](financeiro/endereco.py)

### Descrições dos Testes Unitários de Endereco

- `test_cria_endereco_valido_minimo`: Garante que o construtor aceita os 5 campos obrigatórios com complemento e cep em `None`, gerando o texto base correto em `formatado`.
- `test_cria_endereco_completo_com_mascara_cep`: Garante a sanitização do CEP (retirando o hífen), a geração de `cep_formatado` e a composição de todos os dados (incluindo complemento) em `formatado`.
- `test_converte_estado_para_maiusculo`: Valida a regra de formatação automática da sigla da UF para maiúsculas (ex: `"pr"` $\rightarrow$ `"PR"`).
- `test_erro_cep_com_tamanho_invalido`: Garante que CEPs com mais ou menos de 8 dígitos disparam `ValueError`.
- `test_erro_campos_obrigatorios_vazios`: Usa parametrização para testar isoladamente que deixar qualquer um dos campos obrigatórios em branco dispara `ValueError`.

**Arquivo:** [`tests/test_endereco.py`](tests/test_endereco.py)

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

**Arquivo:** [`financeiro/estabelecimento.py`](financeiro/estabelecimento.py)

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

**Arquivo:** [`tests/test_estabelecimento.py`](tests/test_estabelecimento.py)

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
5. **Especializações:**
    - `CarteiraFisica`: `permite_pagamento_eletronico` retorna `False`.
    - `ContaBancaria`: Exige `instituicao`; `permite_pagamento_eletronico` retorna `True`.

**Arquivo:** [`financeiro/conta.py`](financeiro/conta.py)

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

**Arquivo:** [`tests/test_conta.py`](tests/test_conta.py)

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

**Arquivo:** [`financeiro/cartao.py`](financeiro/cartao.py)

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

**Arquivo:** [`financeiro/forma_pagamento.py`](financeiro/forma_pagamento.py)

### Descrições dos Testes Unitários de FormaPagamento

- `test_dinheiro_valido_com_carteira_fisica`: Garante que a forma `Dinheiro` aceita com sucesso uma `CarteiraFisica`.
- `test_erro_dinheiro_com_conta_bancaria`: Garante que tentar usar `Dinheiro` com uma `ContaBancaria` dispara `ValueError`.
- `test_pix_valido_com_conta_bancaria`: Garante que o `Pix` valida com sucesso qualquer conta bancária que suporte transações eletrônicas.
- `test_erro_pix_com_carteira_fisica`: Valida a recusa de transações `Pix` quando associadas a cédulas físicas da `CarteiraFisica`.
- `test_cartao_debito_valido_com_conta_bancaria`: Garante a aceitação de `CartaoDebito` vinculado a uma `ContaBancaria`.
- `test_erro_cartao_debito_com_carteira_fisica`: Garante que `CartaoDebito` não permite pagamento vindo de `CarteiraFisica`.
- `test_transferencia_valida_com_conta_eletronica`: Garante que `Transferencia` valida contas com suporte eletrônico.
- `test_igualdade_entre_formas_pagamento`: Valida que duas instâncias da mesma classe de pagamento são consideradas iguais (`==`).

**Arquivo:** [`tests/test_forma_pagamento.py`](tests/test_forma_pagamento.py)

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

**Arquivo:** [`tests/test_cartao_credito.py`](tests/test_cartao_credito.py)

## 8. Módulo Juros (Strategy)

### Regras de Negócio de Juros

1. **Contrato (`EstrategiaJuros`):** Todas as implementações recebem as mesmas entradas (capital, taxa por período e número de períodos) e devolvem o montante (`calcular_montante`) ou só a parte dos juros (`calcular_juros`).
2. **`JurosSimples`:** M = C × (1 + i × n). Os juros incidem sempre sobre o capital inicial.
3. **`JurosCompostos`:** M = C × (1 + i)ⁿ. Juros sobre juros.
4. **Validação centralizada:** Capital, taxa e períodos negativos disparam `ValueError`. A validação e o arredondamento ficam na classe base (`calcular_montante`); cada implementação escreve apenas a sua fórmula (`_montante_bruto`).
5. **Precisão:** Os cálculos usam `Decimal` e o resultado é arredondado para centavos com `quantize` (arredondamento comercial, `ROUND_HALF_UP`).

**Arquivo:** [`financeiro/juros.py`](financeiro/juros.py)

## 9. Módulo Rendimento (Strategy)

### Regras de Negócio de Rendimento

1. **Contrato (`EstrategiaRendimento`):** Dado o valor aplicado e quantos meses se passaram, informa quanto vale a aplicação (`calcular_saldo`) e quanto rendeu (`calcular_rendimento`).
2. **`SemRendimento`:** O valor não rende (reserva parada). É a estratégia padrão do `Investimento`, equivalente ao `SemDesconto` do e-commerce.
3. **`RendimentoPoupanca`:** Taxa mensal fixa, 0,5% ao mês por padrão. Simplificação consciente: a regra real da poupança usa TR e muda conforme a Selic.
4. **`RendimentoPrefixado`:** Taxa combinada no dia da aplicação, que não muda.
5. **Reaproveitamento por composição (`RendimentoTaxaFixa`):** Poupança e pré-fixado não refazem a conta de juros: guardam uma `EstrategiaJuros` (juros compostos por padrão) e delegam o cálculo a ela, como o `Cupom` reaproveita a `EstrategiaDesconto`.
6. **`RendimentoPosfixado`:** Rende um percentual de um índice que muda todo mês (ex.: 110% do CDI). Recebe a lista de taxas mensais do índice; se faltarem taxas para os meses pedidos, dispara `ValueError`.
7. **Validação:** Valor aplicado precisa ser maior que zero, meses não podem ser negativos e taxas precisam ser positivas.

**Arquivo:** [`financeiro/rendimento.py`](financeiro/rendimento.py)

## 10. Módulo Correção Monetária (Strategy)

### Regras de Negócio de Correção Monetária

1. **Contrato (`CorrecaoMonetaria`):** Corrige um valor pela variação de um índice ao longo de N meses (`corrigir`). As variações mensais são informadas pelo usuário e é obrigatório informar pelo menos uma.
2. **`CorrecaoIndiceAcumulado`:** Índices de inflação, em que as variações se acumulam: fator = (1 + v₁) × (1 + v₂) × … × (1 + vₙ).
3. **IPCA e INPC são instâncias, não classes:** O cálculo é idêntico; só muda a série de números. Criar uma classe para cada índice repetiria código.
4. **`CorrecaoSelic`:** Modelo da Receita Federal para restituições: soma das taxas mensais mais 1% no mês em que o valor é disponibilizado. É um algoritmo diferente (soma, não acumulação), por isso é uma classe própria.
5. **`percentual_acumulado`:** Mostra a variação total do período em %.
6. **Validação:** Valor e meses negativos, ou meses além das variações informadas, disparam `ValueError`.

**Arquivo:** [`financeiro/correcao_monetaria.py`](financeiro/correcao_monetaria.py)

### Descrições dos Testes Unitários de Juros, Rendimento e Correção Monetária

- **Juros:** `test_juros_simples_incidem_sempre_sobre_o_capital`, `test_juros_compostos_rendem_juros_sobre_juros` e `test_mesmas_entradas_resultados_diferentes_conforme_a_estrategia` provam que as mesmas entradas geram resultados diferentes conforme a estratégia. `test_zero_periodos_devolve_o_proprio_capital` e `test_juros_rejeitam_entradas_negativas` cobrem os limites.
- **Rendimento:** `test_poupanca_usa_taxa_padrao_de_meio_por_cento`, `test_prefixado_reaproveita_juros_compostos`, `test_posfixado_rende_percentual_do_indice_mes_a_mes` e `test_sem_rendimento_mantem_o_valor` conferem cada estratégia. `test_prefixado_aceita_outra_estrategia_de_juros_por_composicao` prova a composição. `test_posfixado_sem_taxas_suficientes_lanca_erro` e `test_taxa_zero_ou_negativa_e_rejeitada` cobrem os erros.
- **Investimento guardando a estratégia:** `test_investimento_calcula_saldo_pela_estrategia_guardada` (conta só meses completos), `test_investimento_para_de_render_no_vencimento`, `test_vencimento_antes_da_aplicacao_e_rejeitado`, `test_atualizar_rendimento_ate_alimenta_o_fechamento` e `test_investimento_sem_estrategia_nao_rende`.
- `test_nova_estrategia_funciona_sem_editar_investimento`: Cria uma regra de rendimento nova dentro do próprio teste e o `Investimento` funciona com ela sem nenhuma alteração (Open/Closed).
- **Correção monetária:** `test_ipca_e_inpc_sao_a_mesma_regra_com_series_diferentes`, `test_selic_soma_as_taxas_e_aplica_um_por_cento_no_ultimo_mes`, `test_percentual_acumulado_do_indice`, `test_correcao_sem_variacoes_suficientes_lanca_erro`, `test_correcao_exige_ao_menos_uma_variacao` e `test_correcao_rejeita_valor_ou_meses_negativos`.
- `test_ganho_real_desconta_a_inflacao_do_rendimento`: Combina estratégias: o saldo do CDB (rendimento) é comparado com o valor corrigido pelo IPCA (correção monetária).
- `test_juros_de_atraso_dependem_da_estrategia_passada` / `test_conta_paga_em_dia_nao_tem_juros`: A mesma conta atrasada gera juros diferentes conforme a estratégia passada por parâmetro.

**Arquivo:** [`tests/test_estrategias.py`](tests/test_estrategias.py)

## 11. Módulo Lancamento e Especializações (Receita, Despesa, GastoFixo, ContaRecorrente, Investimento)

### Regras de Negócio de Lançamentos

1. **Base Abstrata (`Lancamento`):** Unifica `valor` (`Decimal`), `data`, `conta`, `categoria` e `observacao`. Exige implementação de `_processar_saldo()` e `sinal`. Expõe `descricao` (a observação ou, se não houver, o nome da categoria) e `data_movimento_bancario` (por padrão, a própria data; a `Despesa` pergunta à sua forma de pagamento).
2. **Receita (`Receita`):** Representa entradas financeiras; executa `conta.creditar(valor)` e expõe o sinal `"+"`.
3. **Despesa Base (`Despesa`):** Representa saídas financeiras; valida a compatibilidade com a `FormaPagamento` e **delega a ela** o efeito no dinheiro (`forma_pagamento.processar(...)`). A despesa não sabe se é Pix, débito ou crédito. Expõe o sinal `"-"`.
4. **Gasto Fixo (`GastoFixo` herda de `Despesa`):**
    - Modela despesas contratuais ou financiamentos parcelados.
    - Valida consistência de parcelamento (`1 <= numero_parcela <= total_parcelas`).
    - Registra o `valor_esperado` (valor nominal) e calcula `diferenca_encargos` (`valor_pago - valor_esperado`).
5. **Conta Recorrente (`ContaRecorrente` herda de `Despesa`):**
    - Modela contas de consumo contínuo cujo valor varia a cada fatura (Luz, Água, Gás, etc.).
    - Exige mês e ano de competência e data de vencimento contratual.
    - Detecta pagamento com atraso via `pago_com_atraso` e informa `dias_atraso`.
    - `calcular_juros_atraso(estrategia, taxa_mensal)` recebe a **estratégia de juros por parâmetro** e calcula quanto o atraso custou (mês comercial de 30 dias, 1% ao mês por padrão).
6. **Ativo de Investimento (`Investimento` herda de `Lancamento`):**
    - Modela alocação de capital em ativos patrimoniais (CDB, Tesouro, LCI, etc.) e debita da conta de origem no ato da aplicação.
    - **Guarda a estratégia de rendimento como atributo** (`estrategia_rendimento`, padrão `SemRendimento`). O `indexador` agora vem da própria estratégia (ex.: `"110% CDI"`).
    - `saldo_em(data)` calcula o saldo pela estratégia, contando apenas meses completos e **parando no vencimento**. Vencimento anterior à aplicação dispara `ValueError`.
    - `atualizar_rendimento_ate(data)` grava esse saldo em `saldo_atualizado`; `atualizar_rendimento(novo_saldo)` continua existindo para ajuste manual (ex.: valor informado pelo banco).
    - `ganho_real(correcao, data)` recebe uma **correção monetária por parâmetro** e mostra quanto o investimento rendeu acima da inflação.
    - Expõe `rendimento_total` nominal e `rentabilidade_percentual`.

**Arquivo:** [`financeiro/lancamento.py`](financeiro/lancamento.py)

### Descrições dos Testes Unitários de Lançamentos

- `test_cria_despesa_debita_saldo_e_aplica_sinal_negativo`: Garante que `Despesa` reduz o saldo da conta e formata com `R$ XX,XX`.
- `test_cria_receita_credita_saldo_e_aplica_sinal_positivo`: Garante que `Receita` aumenta o saldo da conta e formata com `+ R$ XX,XX`.
- `test_cria_gasto_fixo_com_diferenca_de_encargos`: Valida a regra de parcelamento e o cálculo de juros/encargos pagos acima do valor esperado.
- `test_erro_parcela_maior_que_total`: Garante que parcelas inválidas (ex: parcela 13 de 12) disparam `ValueError`.
- `test_cria_conta_recorrente_e_detecta_atraso`: Certifica que contas de consumo recorrente registram competência e identificam pagamentos em atraso.
- `test_investimento_debita_conta_e_atualiza_rendimento`: Garante que o investimento debita a conta e calcula ganho nominal e rentabilidade percentual.

**Arquivo:** [`tests/test_lancamento.py`](tests/test_lancamento.py)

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

**Arquivo:** [`financeiro/fechamento.py`](financeiro/fechamento.py)

### Descrições dos Testes Unitários de Fechamento

- `test_cria_fechamento_com_sucesso`: Garante a inicialização correta com mês e ano válidos.
- `test_fechamento_calcula_encargos_e_contas_atrasadas`: Garante separação de parcelas fixas com divergência de valor e sinalização de atraso.
- `test_fechamento_consolida_patrimonio_e_lucro_investimentos`: Valida o acompanhamento do capital inicial aportado versus patrimônio rendido.
- `test_erro_adicionar_lancamento_de_outro_mes_ou_ano`: Impede a inserção de lançamentos fora da competência.

**Arquivo:** [`tests/test_fechamento.py`](tests/test_fechamento.py)

## 13. Módulo ConciliadorBancario (revisado)

### Regras de Negócio de ConciliadorBancario

1. **Item de Extrato Imutável (`ItemExtrato`):** Representa uma linha do extrato já interpretada pelo importador: `id_transacao`, `data`, `valor` (`Decimal`, negativo nas saídas) e `descricao_bruta`. Valor zero e identificador vazio disparam `ValueError`.
2. **Unicidade de Transações:** IDs repetidos no mesmo extrato disparam `ValueError`.
3. **Movimentos do sistema (`MovimentoBancario`):** O conciliador aceita qualquer objeto com `valor`, `sinal`, `data_movimento_bancario` e `descricao`. `Lancamento` e `Fatura` cumprem esse contrato.
    - `sincronizar_lancamentos` só considera lançamentos **desta conta** que passam pelo banco: compras no crédito e despesas em dinheiro ficam de fora.
    - `sincronizar_faturas` acrescenta as **faturas pagas** dos cartões cuja conta de pagamento é esta.
4. **Regra de pareamento:** Um item do extrato e um movimento formam um par quando têm o **mesmo valor**, o **mesmo sentido** (entrada ou saída, pelo `sinal`, o que também faz investimentos serem conciliados) e datas que diferem no máximo `tolerancia_dias` (padrão 0).
5. **Preferência pelo par exato:** A conciliação roda em duas passadas: primeiro só datas iguais, depois dentro da tolerância. Assim um par aproximado nunca "rouba" o movimento de um par exato.
6. **Resultado (`ResultadoConciliacao`):** Em vez de um dicionário, devolve um objeto com `conciliados` (pares, com `dias_de_diferenca`), `pendentes_no_extrato` (estão no banco e não foram lançados), `pendentes_no_sistema` (foram lançados e não aparecem no banco), `total_pendencias` e `status` (`StatusConciliacao.CONCILIADO` ou `PENDENTE`).
7. **Geração de lançamento (`gerar_lancamento_sugerido`):** Cria a `Receita` ou `Despesa` correspondente a um item pendente do extrato. Como qualquer lançamento, já altera o saldo da conta.

**Arquivo:** [`financeiro/conciliador.py`](financeiro/conciliador.py)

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

**Arquivo:** [`tests/test_conciliador.py`](tests/test_conciliador.py)

## 14. Módulo RelatorioExtrato

### Regras de Negócio de RelatorioExtrato

1. **Consolidação Multidimensional:** Consome o `Fechamento` e o `ResultadoConciliacao` (já calculado), em vez do conciliador: assim o relatório não refaz a conciliação a cada número que precisa.
2. **Separação por Perfil de Despesa:** Classifica as saídas em Gastos Fixos (parcelados), Contas Recorrentes e Gastos Variáveis.
3. **Distribuição por Categoria:** Calcula os montantes e porcentagens de cada categoria sobre o gasto total.
4. **Acompanhamento de Ativos:** Agrupa a posição atualizada, o aporte original e o rendimento nominal e percentual de cada investimento.
5. **Estrutura Pronta para Gráficos (`dados_graficos`):** Expõe matrizes estruturadas para alimentar componentes visuais.
6. **Emissão de Extrato Textual (`gerar_extrato_texto`):** Produz um extrato detalhado para console ou exportação de texto.
7. **Pendências nos dois sentidos:** `movimentacoes_nao_contabilizadas()` (no extrato, não lançadas) e `lancamentos_nao_encontrados_no_banco()` (lançados, não encontrados no extrato).

**Arquivo:** [`financeiro/relatorio.py`](financeiro/relatorio.py)

### Descrições dos Testes Unitários de RelatorioExtrato

- `test_relatorio_dados_graficos_perfil_despesas_e_carteira`: Valida as séries de dados geradas para compor gráficos de perfil de gasto e investimentos.
- `test_extrato_texto_contem_detalhes_especializados`: Confirma que a string do extrato gerado apresenta todas as métricas detalhadas (parcelas, encargos, competências e rendimentos).

**Arquivo:** [`tests/test_relatorio.py`](tests/test_relatorio.py)

## 15. Módulo Leitores de Extrato (Simple Factory)

### Regras de Negócio dos Leitores

1. **Contrato (`Leitor`):** `ler(caminho)` devolve a lista de registros do arquivo, cada um como um dicionário de texto com os **nomes de campo do próprio arquivo**. O leitor entende o formato, mas não o banco: não sabe o que cada campo significa.
2. **`LeitorCSV`:** Usa a primeira linha como cabeçalho e descobre sozinho se o separador é vírgula ou ponto e vírgula. Remove espaços nas pontas e ignora linhas vazias.
3. **`LeitorJSON`:** Aceita uma lista de objetos ou um objeto com a chave `transacoes`, como numa resposta de API. Converte todos os valores para texto, para os importadores receberem sempre o mesmo tipo.
4. **`LeitorOFX`:** Lê o formato padrão de extrato bancário: cada bloco `<STMTTRN>` vira um registro, com as tags como chaves (`DTPOSTED`, `TRNAMT`, `FITID`, `MEMO`...). Como o OFX 1.x não fecha as tags de valor, a leitura é feita com expressões regulares, e não com um leitor de XML.
5. **Codificação:** Os três leitores tentam UTF-8 e, se falhar, Windows-1252, comum em extratos de bancos brasileiros.
6. **Fábrica (`CriadorLeitor`):** `criar_para(caminho)` escolhe o leitor pela extensão (`.csv`, `.json`, `.ofx`, sem diferenciar maiúsculas). Extensão desconhecida dispara `ValueError` listando os formatos aceitos.

**Arquivo:** [`financeiro/importacao/leitores.py`](financeiro/importacao/leitores.py)

### Descrições dos Testes Unitários dos Leitores

- `test_leitor_csv_le_registros_com_os_nomes_do_cabecalho`: Lê o extrato de exemplo do Nubank.
- `test_leitor_csv_aceita_ponto_e_virgula` / `test_leitor_csv_ignora_linhas_em_branco_e_espacos` / `test_leitor_csv_aceita_arquivo_em_windows_1252` / `test_leitor_csv_vazio_devolve_lista_vazia`: Variações reais de arquivos CSV.
- `test_leitor_json_le_os_mesmos_registros_que_o_csv`: O JSON de exemplo tem o mesmo conteúdo do CSV, e o resultado é igual.
- `test_leitor_json_aceita_lista_direta_e_converte_valores_para_texto` / `test_leitor_json_rejeita_estrutura_invalida`: Formatos aceitos e recusados.
- `test_leitor_ofx_transforma_cada_transacao_em_um_registro` / `test_leitor_ofx_rejeita_arquivo_que_nao_e_ofx`: Leitura do OFX do Banco do Brasil.
- `test_criador_escolhe_o_leitor_pela_extensao` / `test_criador_rejeita_formato_desconhecido`: A Simple Factory.

**Arquivo:** [`tests/test_leitores.py`](tests/test_leitores.py)

## 16. Módulo Importadores por Banco (Simple Factory)

### Regras de Negócio dos Importadores

1. **Contrato (`Importador`):** `importar(registros)` transforma os registros do leitor em uma lista de `ItemExtrato`. É um **método-molde**: o fluxo (verificar os campos obrigatórios, converter cada registro, montar o item) é o mesmo para todos os bancos; cada subclasse só diz como ler a data, o valor, o identificador e a descrição.
2. **`ImportadorNubank`:** Campos `Data` (dd/mm/aaaa), `Valor` (ponto decimal, negativo nas saídas), `Identificador` e `Descrição`. Vale para o CSV e para o JSON, que usam os mesmos nomes de campo.
3. **`ImportadorBancoDoBrasil`:** Extrato em OFX: `DTPOSTED` (só os 8 primeiros dígitos, aaaammdd), `TRNAMT`, `FITID` e `MEMO` (ou `NAME`, se não houver `MEMO`).
4. **Erros claros:** Campo obrigatório faltando indica o número do registro, os campos e pergunta se o arquivo é mesmo daquele banco. Data ou valor inválido (ou valor zero) também indicam o registro.
5. **Fábrica (`CriadorImportador`):** `criar(banco)` recebe o enum `Banco` (`NUBANK`, `BANCO_DO_BRASIL`) e devolve o importador. O banco vem da configuração da conta, e não é adivinhado pelo conteúdo do arquivo.
6. **Os layouts são simplificados:** Os arquivos de exemplo em `dados/` são fictícios e seguem um layout baseado nos extratos desses bancos, não uma especificação oficial.

**Arquivo:** [`financeiro/importacao/importadores.py`](financeiro/importacao/importadores.py)

### Descrições dos Testes Unitários dos Importadores

- `test_nubank_converte_data_valor_identificador_e_descricao` / `test_nubank_importa_o_extrato_csv_de_exemplo`: Conversões do layout do Nubank.
- `test_nubank_csv_e_json_geram_os_mesmos_itens`: O importador não depende do formato do arquivo, só do banco.
- `test_nubank_campo_faltando_indica_o_registro_e_o_campo` / `test_nubank_dado_invalido_gera_erro_claro`: Mensagens de erro úteis.
- `test_banco_do_brasil_importa_o_extrato_ofx_de_exemplo` / `test_banco_do_brasil_usa_name_quando_nao_ha_memo`: Conversões do layout do Banco do Brasil.
- `test_extrato_de_um_banco_no_importador_de_outro_e_recusado`: Usar o importador errado gera erro, em vez de dados errados.
- `test_criador_escolhe_o_importador_pelo_banco` / `test_criador_exige_o_enum_banco`: A Simple Factory.

**Arquivo:** [`tests/test_importadores.py`](tests/test_importadores.py)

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

**Arquivo:** [`financeiro/exportacao.py`](financeiro/exportacao.py)

### Descrições dos Testes Unitários da Exportação

- `test_cada_exportador_cria_o_documento_do_seu_formato`: O factory method de cada subclasse.
- `test_roteiro_do_relatorio_e_o_mesmo_para_qualquer_formato`: Um exportador e um documento criados dentro do próprio teste registram as chamadas; prova que o roteiro é do método-molde e que um formato novo só precisa implementar `criar_documento()`.
- `test_sem_conciliacao_as_tabelas_de_conciliacao_nao_aparecem`: O relatório funciona sem conciliação.
- `test_csv_usa_ponto_e_virgula_e_numeros_sem_simbolo_de_moeda` / `test_html_e_uma_pagina_completa_com_valores_formatados` / `test_html_escapa_caracteres_especiais` / `test_markdown_gera_tabelas_com_valores_alinhados_a_direita`: O conteúdo de cada formato.
- `test_tabela_vazia_e_indicada_em_vez_de_sumir`: Regra 4.
- `test_exportar_grava_o_arquivo_com_a_extensao_do_formato`: A gravação em disco.

**Arquivo:** [`tests/test_exportacao.py`](tests/test_exportacao.py)

## 18. Módulo Serviço de Importação e Raiz de Composição (Injeção de Dependências)

### Regras de Negócio do Serviço e da Raiz de Composição

1. **`ServicoImportacao` recebe seus colaboradores pelo construtor:** `CriadorLeitor`, `CriadorImportador` e `ExportadorRelatorio`. Não há valores padrão: um padrão que instanciasse uma classe concreta dentro do serviço esconderia a dependência e anularia a injeção.
2. **`importar_extrato(caminho, banco)`:** Pede o leitor ao criador de leitores (pelo arquivo) e o importador ao criador de importadores (pelo banco).
3. **`conciliar(...)`:** Importa o extrato e cria um `ConciliadorBancario` **para aquela chamada**, com a conta, os lançamentos, as faturas dos cartões e a tolerância de dias.
4. **`gerar_relatorio(...)`:** Monta o `RelatorioExtrato` e entrega ao exportador injetado.
5. **`processar_mes(...)`:** O fluxo completo do mês: ler → importar → conciliar → exportar. Recebe também `lancamentos_anteriores`, para movimentos de outros meses que aparecem no extrato (como compras do mês passado cuja fatura foi paga neste mês).
6. **Raiz de composição (`financeiro/app.py`):** `montar_aplicacao(formato_relatorio)` é o único lugar que conhece as classes concretas e monta o serviço. `executar_demonstracao()` monta o cenário de outubro/2026 e roda o fluxo; o bloco `if __name__ == "__main__"` permite executar com `python -m financeiro.app`.

**Arquivo:** [`financeiro/servicos.py`](financeiro/servicos.py)

**Arquivo:** [`financeiro/app.py`](financeiro/app.py)

### Descrições dos Testes Unitários do Serviço

- `test_importa_extrato_escolhendo_leitor_pelo_arquivo_e_importador_pelo_banco`: Os três extratos de exemplo, com os colaboradores reais.
- **Dublês no lugar dos colaboradores reais, sem editar o serviço:**
    - `test_leitor_fake_dispensa_arquivo_de_verdade`: Um `LeitorFake` devolve registros fixos; o caminho passado nem existe.
    - `test_conciliar_usa_o_extrato_lido_pelo_leitor_injetado`: A conciliação usa o que o leitor injetado devolveu.
    - `test_processar_mes_entrega_ao_exportador_o_relatorio_do_mes`: Um `ExportadorEspiao` registra o relatório recebido em vez de gravar arquivo.
- `test_erro_do_importador_chega_ao_chamador_com_a_mensagem_original`: O serviço não esconde erros.
- `test_raiz_de_composicao_monta_o_servico_com_o_exportador_escolhido` / `test_raiz_de_composicao_rejeita_formato_desconhecido`: A raiz de composição.
- `test_demonstracao_gera_o_relatorio_de_outubro`: Roda a demonstração inteira e confere o resultado.

**Arquivo:** [`tests/test_servicos.py`](tests/test_servicos.py)

## 19. Validação Geral

Para verificar a integridade da suíte de testes com todas as novas classes:

```bash
pytest -v
```

Para rodar a demonstração ponta a ponta:

```bash
python -m financeiro.app
```

## 20. Decisões de Projeto

### Entrega 3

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

A raiz de composição é `montar_aplicacao()`, em `financeiro/app.py`: é o único lugar do código que conhece as classes concretas usadas pelo serviço.

Hoje é possível substituir, sem editar o `ServicoImportacao`:
- **O exportador:** basta passar outro formato a `montar_aplicacao()` (`"csv"`, `"html"` ou `"md"`), ou qualquer subclasse nova de `ExportadorRelatorio`.
- **O criador de leitores:** nos testes, um `CriadorLeitorFake` devolve um `LeitorFake` que nem abre arquivo (`test_leitor_fake_dispensa_arquivo_de_verdade`).
- **O exportador por um espião:** `test_processar_mes_entrega_ao_exportador_o_relatorio_do_mes` usa um `ExportadorEspiao` que só registra o relatório recebido.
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

## 21. Limitações Conhecidas

Pontos que ficaram fora desta entrega de forma consciente:

- **Poupança simplificada:** usa uma taxa mensal fixa (0,5% por padrão). A regra real usa TR e muda conforme a Selic.
- **Correção pela Selic:** as taxas mensais são somadas, seguindo a prática da Receita Federal para restituições. As fontes consultadas confirmam a Selic acumulada mensalmente e o acréscimo de 1%, mas não detalham se a acumulação é soma ou capitalização.
- **Banco informado, não detectado:** o importador é escolhido pelo banco informado na chamada; o sistema não tenta descobrir o banco pelo conteúdo do arquivo. Um arquivo do banco errado gera erro claro, mas não é redirecionado automaticamente.
- **Layouts de extrato simplificados:** os arquivos de exemplo são fictícios, e o leitor de OFX trata o formato 1.x de forma simplificada (por expressões regulares).
- **Conciliação por valor exato:** a tolerância é só de datas; um mesmo pagamento com centavos de diferença (tarifa embutida, por exemplo) fica pendente nos dois lados.
- **Saldo da conta x fechamento:** pelo regime de competência, a compra no crédito entra no fechamento do mês da compra, mas o dinheiro só sai da conta quando a fatura é paga. Por isso o saldo da conta e o resultado do fechamento não precisam coincidir no mesmo mês.
- **Efeito colateral no construtor:** criar um `Lancamento` já altera o saldo da `Conta`.
- **Registro global de categorias:** `Categoria` guarda as categorias cadastradas num atributo de classe; os testes precisam limpar esse registro com `limpar_cadastros()`.
- **Investimento sem resgate:** a aplicação tira o dinheiro da conta, mas o resgate ainda não foi modelado.
