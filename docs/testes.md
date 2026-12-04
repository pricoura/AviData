# AviData — Plano e resultados dos testes funcionais

**Disciplina:** Projeto de Inovação III — Unidade 2  
**Projeto:** AviData — Sistema de Gestão de Pequenos Criatórios  
**Ambiente:** Aplicação web desenvolvida em Flask/Python, com banco de dados SQLite.  
**Responsável:** Autora do projeto.  
**Data dos testes:** 3 e 4 de dezembro de 2026.

## 1. Objetivo

Verificar o funcionamento das principais funcionalidades do AviData, especialmente autenticação, separação de dados entre usuários, cadastro, consulta, edição e exclusão de lotes de aves e atualização dos indicadores do Dashboard.

Os testes foram realizados no navegador, utilizando o sistema em execução local e contas de usuário distintas.

## 2. Casos de teste

| ID | História / Regra | Cenário de teste | Resultado obtido | Status |
|---|---|---|---|---|
| CT01 | US01 | Criar conta com dados válidos e e-mail ainda não utilizado. | Conta adicional cadastrada e utilizada para acessar o sistema. | Passou |
| CT02 | US01 | Tentar cadastrar e-mail já existente. | Teste ainda não realizado especificamente para verificar a mensagem de duplicidade. | Pendente |
| CT03 | US02 | Tentar entrar com senha incorreta. | Teste de senha incorreta ainda não documentado. | Pendente |
| CT04 | US02 | Entrar com credenciais válidas. | Autenticação realizada com sucesso, permitindo acesso às páginas internas. | Passou |
| CT05 | US04 / RN01 | Criar conta nova e consultar painel, lotes e gastos. | A conta de teste iniciou sem apresentar os registros da conta original. | Passou |
| CT06 | US05 / RN02 | Cadastrar lote com dados válidos. | Lote TESTE001 cadastrado com 10 aves e exibido no sistema. | Passou |
| CT07 | US06 | Consultar lotes cadastrados. | Os lotes cadastrados foram apresentados na listagem de aves. | Passou |
| CT08 | US07 | Editar um lote existente. | Quantidade do lote TESTE001 alterada de 10 para 15 aves e exibida após a edição. | Passou |
| CT09 | US08 | Solicitar exclusão de lote e cancelar. | Confirmação de exclusão visualizada, mas o comportamento do cancelamento ainda não foi verificado. | Pendente |
| CT10 | US08 | Confirmar exclusão de lote de demonstração. | Exclusão do lote TESTE001 realizada e resultado conferido na interface. | Passou |
| CT11 | RN02 | Tentar cadastrar lote com quantidade negativa. | Teste de validação negativa ainda não documentado. | Pendente |
| CT12 | US09 | Conferir total de aves no Dashboard após edição. | Dashboard consultado após a atualização do lote para 15 aves. | Passou |
| CT13 | RN03 | Registrar movimentação válida de aves. | Funcionalidade apresentada nas evidências; teste específico de inclusão e persistência ainda não documentado. | Pendente |
| CT14 | RN03 | Registrar produção válida de ovos. | Funcionalidade apresentada nas evidências; teste específico de inclusão e persistência ainda não documentado. | Pendente |
| CT15 | RN04 | Registrar gasto válido. | Funcionalidade apresentada nas evidências; teste específico de inclusão e atualização dos totais ainda não documentado. | Pendente |
| CT16 | US03 | Encerrar sessão e tentar acessar página restrita. | Encerramento de sessão utilizado, mas tentativa de acesso sem autenticação ainda não documentada. | Pendente |

## 3. Evidências dos testes

As capturas de tela do sistema foram reunidas no arquivo:

**`docs/prints.pdf`**

O documento apresenta evidências visuais das seguintes funcionalidades:

- Login e cadastro de usuários.
- Dashboard.
- Cadastro de aves.
- Consulta de lotes.
- Edição de registros.
- Confirmação e execução da exclusão.
- Entradas e saídas de aves.
- Registro de produção de ovos.
- Gestão de gastos e gráficos.
- Consulta ao banco de dados, quando incluída no documento.

As evidências registram telas reais da aplicação, e não somente o protótipo produzido no Figma.

## 4. Registro de falhas e correções

Durante o desenvolvimento do AviData, foram realizados ajustes no funcionamento da aplicação, especialmente na organização das funcionalidades e na separação de informações por conta de usuário.

Os testes documentados como aprovados foram executados após esses ajustes.

Os cenários ainda não executados ou não suficientemente documentados permanecem identificados como pendentes, sem atribuição de aprovação.

## 5. Resultado parcial consolidado

| Indicador | Quantidade |
|---|---:|
| Total de casos planejados | 16 |
| Testes executados e aprovados | 8 |
| Testes executados e reprovados | 0 |
| Testes pendentes de verificação | 8 |

## 6. Considerações finais

Os testes realizados demonstraram o funcionamento das operações principais de gerenciamento de lotes de aves, incluindo cadastro, consulta, edição e exclusão, além do acesso autenticado e da atualização de informações apresentadas no Dashboard.

Os cenários pendentes foram mantidos no plano para indicar as verificações adicionais necessárias, preservando a transparência do registro dos testes.

O projeto encontra-se na etapa de consolidação da documentação e preparação da versão MVP para entrega acadêmica.
