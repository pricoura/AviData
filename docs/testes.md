AviData — Plano de testes funcionais
Disciplina: Projeto de Inovação III — Unidade 2  
Projeto: AviData — Sistema de Gestão de Pequenos Criatórios  
Ambiente: Aplicação Flask/Python, banco SQLite, acesso local pelo navegador.  
Responsável: autora do projeto.
> **Instrução:** executar os cenários abaixo, preferencialmente com contas e registros de demonstração. Preencher a coluna **Resultado obtido** com o que realmente aconteceu e substituir **Pendente** por **Passou** ou **Falhou**. Não declarar testes como aprovados antes de realizá-los. Registrar evidências em `docs/prints/` sem expor senhas ou dados pessoais.
Casos de teste
ID	História / regra	Cenário de teste	Resultado esperado	Resultado obtido	Status
CT01	US01	Criar conta com dados válidos e e-mail ainda não utilizado.	Conta criada e possibilidade de autenticação.	A preencher após teste.	Pendente
CT02	US01	Tentar cadastrar e-mail já existente.	Cadastro duplicado recusado; mensagem adequada.	A preencher após teste.	Pendente
CT03	US02	Tentar entrar com senha incorreta.	Acesso recusado sem abrir área interna.	A preencher após teste.	Pendente
CT04	US02	Entrar com credenciais válidas.	Login realizado e painel inicial exibido.	A preencher após teste.	Pendente
CT05	US04 / RN01	Criar uma conta nova e consultar painel, lotes e gastos.	Conta nova inicia sem registros de outra conta.	A preencher após teste.	Pendente
CT06	US05 / RN02	Cadastrar lote com código, tipo de ave, quantidade, data e situação válidos.	Lote salvo no SQLite e exibido na listagem.	A preencher após teste.	Pendente
CT07	US06	Consultar lotes cadastrados.	Dados gravados são recuperados do banco e apresentados.	A preencher após teste.	Pendente
CT08	US07	Editar um lote existente e salvar as alterações.	Dados atualizados são exibidos e persistidos.	A preencher após teste.	Pendente
CT09	US08	Solicitar exclusão de um lote e cancelar.	Confirmação exibida; lote preservado após cancelamento.	A preencher após teste.	Pendente
CT10	US08	Confirmar exclusão de um lote de demonstração sem registros vinculados.	Lote removido da listagem e do banco.	A preencher após teste.	Pendente
CT11	RN02	Tentar cadastrar lote com quantidade negativa.	Sistema recusa o valor inválido.	A preencher após teste.	Pendente
CT12	US09	Conferir o total de aves no Dashboard após cadastrar/editar um lote.	Indicador reflete os dados da conta autenticada.	A preencher após teste.	Pendente
CT13	RN03	Registrar uma movimentação válida de aves para um lote.	Movimentação salva, vinculada ao lote e à conta.	A preencher após teste.	Pendente
CT14	RN03	Registrar uma produção válida de ovos para um lote.	Registro de ovos salvo e apresentado no histórico.	A preencher após teste.	Pendente
CT15	RN04	Registrar gasto com data, categoria, descrição e valor positivo.	Gasto salvo; histórico e resumo financeiro atualizados.	A preencher após teste.	Pendente
CT16	US03	Clicar em “Sair do sistema” e tentar acessar página restrita.	Sessão encerrada e novo login exigido.	A preencher após teste.	Pendente
Evidências a registrar
Salvar capturas reais do sistema em `docs/prints/`, com nomes descritivos, como `CT06-cadastro-lote.png`, `CT07-lista-lotes.png`, `CT08-edicao-lote.png`, `CT09-confirmacao-exclusao.png`, `CT10-exclusao-concluida.png`, `CT05-conta-nova-vazia.png` e `banco-registros-sqlite.png`. Utilizar somente dados fictícios nas capturas compartilhadas.
Registro de falhas e correções
Para qualquer teste que falhar, registrar: ID do teste, comportamento observado, causa identificada (se conhecida), correção aplicada (se houver), data da nova execução e resultado da nova execução. Não apagar o histórico de uma falha real.
Resultado final
Testes executados: a preencher.  
Aprovados: a preencher.  
Falhos: a preencher.  
Pendentes: a preencher.
