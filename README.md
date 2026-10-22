# Sistema de Gestão Financeira Pessoal (POO II)

## Entrega 2 — Padrão Strategy (DATA_DA_ENTREGA)

Nesta entrega o padrão **Strategy** foi aplicado quatro vezes no domínio financeiro:

| Estratégia | Interface | Implementações | Onde é usada |
|---|---|---|---|
| Rendimento | `EstrategiaRendimento` | `SemRendimento`, `RendimentoPoupanca`, `RendimentoPrefixado`, `RendimentoPosfixado` | atributo do `Investimento` |
| Juros | `EstrategiaJuros` | `JurosSimples`, `JurosCompostos` | parâmetro de `ContaRecorrente.calcular_juros_atraso()` e composição dentro do rendimento |
| Correção monetária | `CorrecaoMonetaria` | `CorrecaoIndiceAcumulado` (IPCA, INPC), `CorrecaoSelic` | parâmetro de `Investimento.ganho_real()` |
| Forma de pagamento | `FormaPagamento` | `Dinheiro`, `Pix`, `CartaoDebito`, `Transferencia`, `CartaoCredito` | atributo da `Despesa` |

Todos os valores em dinheiro passaram a ser `Decimal` com 2 casas (módulo `moeda`), em vez de `float`.

Também foram criados o **cartão de crédito** (`Cartao`) e a **fatura** (`Fatura`), com limite acumulado e fechamento mensal. A conciliação bancária continua como estava e será revista na Entrega 3, junto com a leitura e importação de extratos.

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
- **Dependência (todas as classes com valores ⇢ `moeda`):** Conversão, arredondamento e formatação de dinheiro ficam num único módulo.
- **Generalização / Herança (△):**
    - `Conta` ← `CarteiraFisica`, `ContaBancaria`
    - `FormaPagamento` ← `Dinheiro`, `Pix`, `CartaoDebito`, `Transferencia`, `CartaoCredito`
    - `Lancamento` ← `Receita`, `Despesa`, `Investimento`
    - `Despesa` ← `GastoFixo`, `ContaRecorrente`
    - `EstrategiaJuros` ← `JurosSimples`, `JurosCompostos`
    - `EstrategiaRendimento` ← `SemRendimento`, `RendimentoTaxaFixa` (← `RendimentoPoupanca`, `RendimentoPrefixado`), `RendimentoPosfixado`
    - `CorrecaoMonetaria` ← `CorrecaoIndiceAcumulado`, `CorrecaoSelic`

### Diagramas de classes

O sistema foi dividido em quatro diagramas, um por área. Cada área tem uma cor, e uma classe com **borda tracejada** é detalhada em outro diagrama (aparece só para mostrar a ligação). Os números em vermelho são a **multiplicidade**: `1` (exatamente um), `0..1` (um ou nenhum), `*` (vários).

<p align="center"><img src="docs/diagramas/0_legenda.svg" alt="Legenda dos tipos de relacionamento" width="420"></p>

#### 1. Contas e formas de pagamento

Hierarquia de contas, a estratégia de pagamento e o cartão de crédito com suas faturas.

![Diagrama de contas e formas de pagamento](docs/diagramas/1_contas_e_pagamentos.svg)

#### 2. Lançamentos e cadastros

Hierarquia de lançamentos e as classes de cadastro (categoria, estabelecimento, endereço).

![Diagrama de lançamentos e cadastros](docs/diagramas/2_lancamentos.svg)

#### 3. Estratégias de cálculo

As três famílias de Strategy. No topo, quem usa cada estratégia: o `Investimento` **guarda** o rendimento (atributo) e **recebe** a correção monetária (parâmetro); a `ContaRecorrente` **recebe** os juros (parâmetro). O `RendimentoTaxaFixa` reaproveita os juros por composição.

![Diagrama das estratégias de cálculo](docs/diagramas/3_estrategias.svg)

#### 4. Fechamento, conciliação e relatório

Classes que consolidam os lançamentos de um período.

![Diagrama de fechamento, conciliação e relatório](docs/diagramas/4_consolidacao.svg)

> Os diagramas são gerados a partir de `docs/diagramas/gerar.py` com o [Graphviz](https://graphviz.org/). Para alterar um diagrama, edite o script e rode `python docs/diagramas/gerar.py docs/diagramas`.

## 1. Primeiros Passos e Ambiente

```bash
mkdir -p financeiro tests
python3 -m venv .venv
source .venv/bin/activate
pip install pytest
pip freeze > requirements.txt
touch financeiro/__init__.py tests/__init__.py
```

## 2. Módulo Moeda

### Regras de Negócio de Moeda

1. **Todo valor em reais é `Decimal` com 2 casas.** O sistema aceita `int`, `float`, `str` ou `Decimal` na entrada e converte com `dinheiro()`.
2. **Conversão pelo texto do número:** `para_decimal()` converte usando `str()`, para não herdar o erro de representação do `float` (`Decimal(0.1)` não é igual a `Decimal("0.1")`). Taxas usam `para_decimal()` sem arredondar, porque têm mais de 2 casas.
3. **Arredondamento comercial:** `arredondar()` leva para centavos com `ROUND_HALF_UP` (0,005 sobe para 0,01).
4. **Booleano não é número:** `True`/`False` disparam `TypeError`.
5. **Formatação única:** `formatar_brl()` (R$ 1.234,56 e - R$ 80,00 para negativos) e `formatar_percentual()` (12,50%). Antes essa formatação estava copiada em quatro classes.

**Arquivo:** [`financeiro/moeda.py`](financeiro/moeda.py)

### Descrições dos Testes Unitários de Moeda

- `test_decimal_evita_o_erro_classico_do_float`: Mostra que em `float` 0,1 + 0,2 não é 0,3, e que na `Conta` o resultado é exato.
- `test_valores_sao_arredondados_para_centavos_comercialmente`: Valida o arredondamento para centavos.
- `test_conversao_usa_o_texto_do_numero_e_nao_a_representacao_binaria`: Garante a conversão correta a partir de `float`.
- `test_booleano_nao_e_aceito_como_valor`: Impede que `True` seja tratado como 1.
- `test_formatacao_brasileira_de_moeda_e_percentual`: Valida as máscaras de moeda e de percentual.

**Arquivo:** [`tests/test_moeda.py`](tests/test_moeda.py)

## 3. Módulo Categoria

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

## 4. Módulo Endereco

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

## 5. Módulo Estabelecimento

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

## 6. Módulo Conta

### Regras de Negócio de Conta

1. **Identificação obrigatória:** Toda conta exige um nome não vazio.
2. **Saldo inicial monetário:** O `saldo_inicial` é opcional, com padrão R$ 0,00, e é guardado como `Decimal`.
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

**Arquivo:** [`tests/test_conta.py`](tests/test_conta.py)

## 7. Módulo Cartão de Crédito e Fatura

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

**Arquivo:** [`financeiro/cartao.py`](financeiro/cartao.py)

## 8. Módulo FormaPagamento (Strategy)

### Regras de Negócio de FormaPagamento

1. **Contrato da estratégia:** Define `descricao`, `validar_conta(conta)` (de qual tipo de conta pode sair) e `processar(conta, valor, data)` (o que acontece com o dinheiro).
2. **Comportamento padrão (à vista):** `processar` debita o valor da conta na hora. `Dinheiro`, `Pix`, `CartaoDebito` e `Transferencia` usam esse comportamento e mudam apenas a validação:
    - `Dinheiro`: aceita apenas `CarteiraFisica`.
    - `Pix` e `Transferencia`: aceitam contas com `permite_pagamento_eletronico` igual a `True`.
    - `CartaoDebito`: aceita apenas `ContaBancaria`.
3. **`CartaoCredito`:** Sobrescreve `processar`: não mexe no saldo, registra a compra na fatura do `Cartao` e consome o limite. Guarda a fatura em que a compra entrou. Exige que a despesa seja lançada na conta que paga a fatura.
4. **Igualdade:** Duas instâncias da mesma forma sem estado são iguais (`Pix() == Pix()`). Para o crédito, são iguais apenas se apontam para o mesmo cartão.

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

## 9. Módulo Juros (Strategy)

### Regras de Negócio de Juros

1. **Contrato (`EstrategiaJuros`):** Todas as implementações recebem as mesmas entradas (capital, taxa por período e número de períodos) e devolvem o montante (`calcular_montante`) ou só a parte dos juros (`calcular_juros`).
2. **`JurosSimples`:** M = C × (1 + i × n). Os juros incidem sempre sobre o capital inicial.
3. **`JurosCompostos`:** M = C × (1 + i)ⁿ. Juros sobre juros.
4. **Validação centralizada:** Capital, taxa e períodos negativos disparam `ValueError`. A validação e o arredondamento ficam na classe base (`calcular_montante`); cada implementação escreve apenas a sua fórmula (`_montante_bruto`).
5. **Precisão:** Os cálculos usam `Decimal` e arredondam em centavos, com as funções do módulo `moeda`.

**Arquivo:** [`financeiro/juros.py`](financeiro/juros.py)

## 10. Módulo Rendimento (Strategy)

### Regras de Negócio de Rendimento

1. **Contrato (`EstrategiaRendimento`):** Dado o valor aplicado e quantos meses se passaram, informa quanto vale a aplicação (`calcular_saldo`) e quanto rendeu (`calcular_rendimento`).
2. **`SemRendimento`:** O valor não rende (reserva parada). É a estratégia padrão do `Investimento`, equivalente ao `SemDesconto` do e-commerce.
3. **`RendimentoPoupanca`:** Taxa mensal fixa, 0,5% ao mês por padrão. Simplificação consciente: a regra real da poupança usa TR e muda conforme a Selic.
4. **`RendimentoPrefixado`:** Taxa combinada no dia da aplicação, que não muda.
5. **Reaproveitamento por composição (`RendimentoTaxaFixa`):** Poupança e pré-fixado não refazem a conta de juros: guardam uma `EstrategiaJuros` (juros compostos por padrão) e delegam o cálculo a ela, como o `Cupom` reaproveita a `EstrategiaDesconto`.
6. **`RendimentoPosfixado`:** Rende um percentual de um índice que muda todo mês (ex.: 110% do CDI). Recebe a lista de taxas mensais do índice; se faltarem taxas para os meses pedidos, dispara `ValueError`.
7. **Validação:** Valor aplicado precisa ser maior que zero, meses não podem ser negativos e taxas precisam ser positivas.

**Arquivo:** [`financeiro/rendimento.py`](financeiro/rendimento.py)

## 11. Módulo Correção Monetária (Strategy)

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

## 12. Módulo Lancamento e Especializações (Receita, Despesa, GastoFixo, ContaRecorrente, Investimento)

### Regras de Negócio de Lançamentos

1. **Base Abstrata (`Lancamento`):** Unifica `valor` (`Decimal`), `data`, `conta`, `categoria` e `observacao`. Exige implementação de `_processar_saldo()` e `sinal`.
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

## 13. Módulo Fechamento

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

**Arquivo:** [`financeiro/fechamento.py`](financeiro/fechamento.py)

### Descrições dos Testes Unitários de Fechamento

- `test_cria_fechamento_com_sucesso`: Garante a inicialização correta com mês e ano válidos.
- `test_fechamento_calcula_encargos_e_contas_atrasadas`: Garante separação de parcelas fixas com divergência de valor e sinalização de atraso.
- `test_fechamento_consolida_patrimonio_e_lucro_investimentos`: Valida o acompanhamento do capital inicial aportado versus patrimônio rendido.
- `test_erro_adicionar_lancamento_de_outro_mes_ou_ano`: Impede a inserção de lançamentos fora da competência.

**Arquivo:** [`tests/test_fechamento.py`](tests/test_fechamento.py)

## 14. Módulo ConciliadorBancario

### Regras de Negócio de ConciliadorBancario

1. **Item de Extrato Imutável (`ItemExtrato`):** Representa a linha bruta do extrato (OFX/CSV), contendo `id_transacao`, `data`, `valor` e `descricao_bruta`.
2. **Unicidade de Transações:** IDs repetidos no mesmo lote disparam `ValueError`.
3. **Auditoria Contábil (`conciliar`):** Cruza as movimentações bancárias com os lançamentos da conta por data, valor e natureza (débito/crédito).
4. **Detecção de Pendências:** Movimentações não encontradas no sistema são sinalizadas na lista `"pendentes"`.
5. **Geração Automatizada (`gerar_lancamento_sugerido`):** Cria instâncias de `Receita` ou `Despesa` prontas para categorização e persistência.

> A conciliação não mudou nesta entrega e será revista na Entrega 3, junto com a leitura e importação dos extratos.

**Arquivo:** [`financeiro/conciliador.py`](financeiro/conciliador.py)

### Descrições dos Testes Unitários de ConciliadorBancario

- `test_conciliacao_total_quando_todos_lancamentos_batem`: Valida pareamento 100% exato sem pendências.
- `test_detecta_movimentacoes_nao_lancadas_no_extrato`: Identifica lançamentos faltantes que constam no extrato bancário.
- `test_gerar_lancamento_sugerido_para_despesa_e_receita`: Converte pendências em propostas prontas de lançamento.
- `test_impede_itens_duplicados_no_extrato`: Impede a importação de transações duplicadas.

**Arquivo:** [`tests/test_conciliador.py`](tests/test_conciliador.py)

## 15. Módulo RelatorioExtrato

### Regras de Negócio de RelatorioExtrato

1. **Consolidação Multidimensional:** Consome `Fechamento` e `ConciliadorBancario`.
2. **Separação por Perfil de Despesa:** Classifica as saídas em Gastos Fixos (parcelados), Contas Recorrentes e Gastos Variáveis.
3. **Distribuição por Categoria:** Calcula os montantes e porcentagens de cada categoria sobre o gasto total.
4. **Acompanhamento de Ativos:** Agrupa a posição atualizada, o aporte original e o rendimento nominal e percentual de cada investimento.
5. **Estrutura Pronta para Gráficos (`dados_graficos`):** Expõe matrizes estruturadas para alimentar componentes visuais.
6. **Emissão de Extrato Textual (`gerar_extrato_texto`):** Produz um extrato detalhado para console ou exportação de texto.

**Arquivo:** [`financeiro/relatorio.py`](financeiro/relatorio.py)

### Descrições dos Testes Unitários de RelatorioExtrato

- `test_relatorio_dados_graficos_perfil_despesas_e_carteira`: Valida as séries de dados geradas para compor gráficos de perfil de gasto e investimentos.
- `test_extrato_texto_contem_detalhes_especializados`: Confirma que a string do extrato gerado apresenta todas as métricas detalhadas (parcelas, encargos, competências e rendimentos).

**Arquivo:** [`tests/test_relatorio.py`](tests/test_relatorio.py)

## 16. Validação Geral

Para verificar a integridade da suíte de testes com todas as novas classes:

```bash
pytest -v
```

## 17. Decisões de Projeto

### 1. Suas estratégias de rendimento, juros e correção monetária são interfaces separadas ou a mesma interface reaproveitada? Por quê?

**São três interfaces separadas, mas o rendimento reaproveita os juros por composição.**

- **Juros** é o cálculo mais básico: um capital, uma taxa fixa e um número de períodos. `EstrategiaJuros` responde só isso.
- **Rendimento** é um conceito diferente: depende do produto de investimento, não de uma taxa solta. Por isso tem a sua própria interface (`EstrategiaRendimento`). Mas poupança e pré-fixado **são**, no fundo, juros compostos com uma taxa fixa, então em vez de reescrever a fórmula eles guardam uma `EstrategiaJuros` e delegam o cálculo a ela, como o `Cupom` reaproveita a `EstrategiaDesconto`. Já o pós-fixado não cabe em `EstrategiaJuros`, porque a taxa muda todo mês. Se rendimento e juros fossem a mesma interface, o pós-fixado seria um encaixe forçado.
- **Correção monetária** também é separada: a entrada não é uma taxa, é uma **série de variações mensais** de um índice, e o resultado não é "quanto rendeu", é "quanto vale esse dinheiro hoje".

### 2. Onde a estratégia escolhida é guardada: passada por parâmetro, ou como atributo de outra entidade? Por quê?

Depende da estratégia, e a regra usada foi: **se a regra faz parte do que a entidade é, vira atributo; se é uma escolha do momento do cálculo, vai por parâmetro.**

- **Rendimento → atributo do `Investimento`.** A regra de rendimento é combinada no dia da aplicação e vale até o vencimento. Um CDB pré-fixado não vira poupança no meio do caminho. É o mesmo raciocínio do `Cupom` guardado no `Pedido`.
- **Forma de pagamento → atributo da `Despesa`.** A forma é decidida no momento da compra e faz parte do registro: uma compra feita no crédito continua sendo uma compra no crédito.
- **Juros → parâmetro de `ContaRecorrente.calcular_juros_atraso()`.** A regra de juros de atraso depende do contrato de cada conta e é usada só no momento de calcular.
- **Correção monetária → parâmetro de `Investimento.ganho_real()`.** É uma escolha de análise: o mesmo investimento pode ser comparado com o IPCA e depois com o INPC.

### 3. Que novo tipo de regra você conseguiria adicionar hoje sem editar nenhuma classe já existente?

- **Um novo rendimento** (ex.: LCI com taxa diferenciada): basta criar uma classe que implemente `EstrategiaRendimento`. O teste `test_nova_estrategia_funciona_sem_editar_investimento` faz exatamente isso.
- **Um novo índice de inflação** (ex.: IGP-M): nem precisa de classe nova, é só uma nova instância: `CorrecaoIndiceAcumulado("IGP-M", variacoes)`.
- **Um novo cálculo de juros** (ex.: juros com carência): uma nova `EstrategiaJuros`, que já funcionaria nos juros de atraso e dentro do rendimento pré-fixado.
- **Uma nova forma de pagamento** (ex.: vale-refeição, que só pode sair de uma conta específica): uma nova `FormaPagamento`, sem tocar na `Despesa`.

### 4. Por que a forma de pagamento virou uma Strategy?

Porque as formas de pagamento têm **comportamentos diferentes** com o dinheiro, e não apenas nomes diferentes: dinheiro, Pix e débito tiram o valor do saldo na hora; o cartão de crédito não mexe no saldo, consome o limite e joga a compra numa fatura.

Dinheiro, Pix, débito e transferência têm o **mesmo** efeito (débito imediato) e diferem só na regra de validação da conta. Por isso o débito imediato ficou como comportamento padrão na classe base, e só o `CartaoCredito` sobrescreve `processar`. A variação real de comportamento está no crédito.

## 18. Limitações Conhecidas

Pontos que ficaram fora desta entrega de forma consciente:

- **Poupança simplificada:** usa uma taxa mensal fixa (0,5% por padrão). A regra real usa TR e muda conforme a Selic.
- **Correção pela Selic:** as taxas mensais são somadas, seguindo a prática da Receita Federal para restituições. As fontes consultadas confirmam a Selic acumulada mensalmente e o acréscimo de 1%, mas não detalham se a acumulação é soma ou capitalização.
- **Pagamento da fatura e conciliação:** no extrato do banco aparece o pagamento da fatura, que não é um lançamento do sistema; o conciliador atual vai apontá-lo como pendente. Será tratado na Entrega 3, junto com a leitura e importação dos extratos.
- **Saldo da conta x fechamento:** pelo regime de competência, a compra no crédito entra no fechamento do mês da compra, mas o dinheiro só sai da conta quando a fatura é paga. Por isso o saldo da conta e o resultado do fechamento não precisam coincidir no mesmo mês.
- **Efeito colateral no construtor:** criar um `Lancamento` já altera o saldo da `Conta`.
- **Registro global de categorias:** `Categoria` guarda as categorias cadastradas num atributo de classe; os testes precisam limpar esse registro com `limpar_cadastros()`.
- **Investimento sem resgate:** a aplicação tira o dinheiro da conta, mas o resgate ainda não foi modelado.
