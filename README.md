# AviData — Sistema de Gestão de Pequenos Criatórios

**Projeto acadêmico — Projeto de Inovação III | Unidade 2**

## Descrição

O **AviData** é uma aplicação web para auxiliar pequenos criadores de aves no registro e acompanhamento do plantel, da produção de ovos e dos gastos do criatório. O sistema reúne essas informações em uma interface com formulários, históricos, indicadores e gráficos.

O projeto surgiu da necessidade de centralizar dados que frequentemente são mantidos em anotações ou planilhas isoladas. O objetivo é facilitar a organização dos registros e o acompanhamento das atividades de pequenos criatórios.

## Tecnologias

- **Python:** linguagem usada na aplicação.
- **Flask:** framework web e gerenciamento das rotas.
- **SQLite:** banco de dados relacional, armazenado localmente.
- **HTML, CSS e JavaScript:** interface e interações nas páginas.
- **Werkzeug:** geração e verificação de hashes das senhas, por meio do Flask.
- **Figma:** prototipação visual da Unidade 1.

## Funcionalidades e situação atual

| Funcionalidade | Situação |
| --- | --- |
| Cadastro de usuários | Implementada |
| Login e encerramento de sessão | Implementada |
| Acesso individualizado aos registros por usuário | Implementada; a visualização das duas contas foi conferida |
| Cadastro, listagem, edição e exclusão de lotes de aves | Implementada |
| Registro e histórico de entradas e saídas de aves | Implementada |
| Registro e histórico de produção de ovos | Implementada |
| Registro e histórico de gastos, com edição e exclusão | Implementada |
| Dashboard com indicadores e gráficos | Implementada |
| Exportação de relatórios em arquivos | Não implementada neste MVP |
| Recuperação de senha por e-mail | Não implementada neste MVP |

> As funcionalidades implementadas devem ser verificadas pelos testes documentados em `docs/testes.md`. A existência de uma tela não substitui o registro do resultado de um teste funcional.

## Estrutura do repositório

```text
AviData/
├── app_usuarios.py           # Aplicação Flask
├── README.md                 # Documentação e instruções
├── .gitignore                # Impede a publicação de arquivos locais/sensíveis
├── db/
│   ├── schema.sql            # Criação das tabelas para uma instalação nova
│   └── seed.sql              # Dados fictícios de demonstração
└── docs/                    # Evidências e documentação do MVP
    ├── modelagem.md
    ├── prints.pdf
    ├── testes.md
    └── validacao.md
```

O arquivo `avidata.db`, os ambientes virtuais e a chave `.avidata_secret_key` **não são distribuídos no repositório público**.

## Como executar no Windows (PowerShell)

**Pré-requisitos:** Python 3 e Git instalados; navegador moderno.

**1. Obter os arquivos:**

```powershell
git clone https://github.com/pricoura/AviData.git
cd AviData
```

**2. Criar e ativar um ambiente virtual:**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install flask
```

Não é necessário ativar o ambiente virtual ao utilizar diretamente o executável `.venv\Scripts\python.exe`.

**3. Criar o banco de dados de demonstração:**

Execute o comando abaixo **somente na pasta de uma instalação nova**, sem um banco `avidata.db` pré-existente:

```powershell
.\.venv\Scripts\python.exe -c "import sqlite3; from pathlib import Path; con=sqlite3.connect('avidata.db'); con.executescript(Path('db/schema.sql').read_text(encoding='utf-8')); con.executescript(Path('db/seed.sql').read_text(encoding='utf-8')); con.close(); print('Banco demonstrativo criado.')"
```

O script `schema.sql` cria a estrutura, e `seed.sql` insere dados **fictícios**. Nunca rode `seed.sql` sobre um banco com registros pessoais ou de produção.

**4. Iniciar o sistema:**

```powershell
.\.venv\Scripts\python.exe app_usuarios.py
```

No navegador, abra `http://127.0.0.1:5000/login`.

**5. Acesso de demonstração (somente para avaliação local):**

- E-mail: `demo@avidata.example`
- Senha: `DemoAviData!2026`

A senha de demonstração é pública e não deve ser reutilizada em qualquer serviço real. Também é possível criar outra conta pelo formulário de cadastro.

**6. Encerrar:** pressione `Ctrl + C` no terminal em que o Flask está em execução.

> Se a porta 5000 estiver ocupada, encerre a outra execução do Flask antes de iniciar novamente. A aplicação utiliza o servidor de desenvolvimento Flask e **não deve ser publicada em produção com `debug=True`**.

## Banco de dados e segurança

O modelo utiliza as tabelas `usuarios`, `lotes`, `movimentacoes`, `registros_ovos`, `gastos` e `avidata_migracoes` (controle técnico de migrações). As entidades operacionais são vinculadas ao usuário por `usuario_id`. O sistema utiliza senhas com hash e consultas SQL parametrizadas.

O arquivo local `.avidata_secret_key` é criado pela aplicação para a assinatura das sessões e deve permanecer fora do GitHub. Não publique o banco real `avidata.db`, senhas, códigos de recuperação, tokens ou chaves secretas.

## Documentação, testes e validação

Os materiais de comprovação devem ser acrescentados à pasta `docs/`:

- `docs/testes.md`: casos de teste, resultados obtidos e status para login, CRUD e regras de negócio.
- `docs/prints/`: imagens **reais do sistema em execução**, operações de CRUD, registros no SQLite e board final.
- `docs/validacao.md`: observações de 2 a 3 participantes do público-alvo, sem inventar resultados.
- Modelagem do banco e registro do protótipo: documentação da Unidade 1 e link do Figma.

**Protótipo no Figma:** [AviData — Protótipo do MVP](https://www.figma.com/proto/8yfdKygbYnfZWJUGI3eEML/AviData-%E2%80%94-Prot%C3%B3tipo-do-MVP-%E2%80%94-Atualizado?node-id=0-1)

## Limitações

- Aplicação de uso local, com servidor de desenvolvimento Flask.
- O banco SQLite é adequado à demonstração acadêmica e ao MVP; o projeto não implementa hospedagem pública ou infraestrutura de produção.
- Não há recuperação de senha por e-mail, exportação de relatórios em arquivos ou integração com serviços externos.
- Validações com participantes, testes reproduzíveis e eventuais ajustes devem ser documentados com resultados reais.

## Autoria

**Priscila Bastos Coura** — Ciência de Dados, Faculdade de Tecnologia e Inovação SENAC-DF.  
**Disciplina:** Projeto de Inovação III.  
**Projeto:** AviData — Sistema de Gestão de Pequenos Criatórios.  
**Ano:** 2026.

## Licença

Projeto acadêmico disponibilizado para avaliação, sem licença de software definida neste repositório.
