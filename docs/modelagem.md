# AviData — Modelagem do banco de dados

**Projeto:** AviData — Sistema de Gestão de Pequenos Criatórios  
**Disciplina:** Projeto de Inovação III — Unidade 2  
**Banco de dados:** SQLite  
**Referência técnica:** `db/schema.sql` do repositório AviData.

## Diagrama entidade-relacionamento (DER)

O diagrama apresenta as seis tabelas do MVP e suas **relações lógicas**. Os campos `usuario_id` vinculam os dados à conta, e os campos `lote_id` vinculam ovos e movimentações ao respectivo lote.

```mermaid
erDiagram
    usuarios ||--o{ lotes : possui
    usuarios ||--o{ movimentacoes : registra
    usuarios ||--o{ registros_ovos : registra
    usuarios ||--o{ gastos : registra
    lotes ||--o{ movimentacoes : recebe
    lotes ||--o{ registros_ovos : produz

    usuarios {
        INTEGER id PK
        TEXT nome
        TEXT email UK
        TEXT senha_hash
        TEXT criado_em
    }
    lotes {
        INTEGER id PK
        TEXT codigo UK
        TEXT tipo_ave
        INTEGER quantidade
        TEXT data_entrada
        TEXT situacao
        INTEGER usuario_id
    }
    movimentacoes {
        INTEGER id PK
        INTEGER lote_id FK
        TEXT data_movimentacao
        TEXT tipo
        INTEGER quantidade
        TEXT motivo
        TEXT criado_em
        INTEGER usuario_id
    }
    registros_ovos {
        INTEGER id PK
        INTEGER lote_id FK
        TEXT data_coleta
        INTEGER quantidade
        TEXT observacoes
        INTEGER usuario_id
    }
    gastos {
        INTEGER id PK
        TEXT data_gasto
        TEXT categoria
        TEXT descricao
        INTEGER valor_centavos
        TEXT criado_em
        REAL quantidade
        TEXT unidade_medida
        INTEGER valor_unitario_centavos
        TEXT fornecedor
        INTEGER usuario_id
    }
    avidata_migracoes {
        TEXT codigo PK
        TEXT executada_em
        INTEGER usuario_original_id
    }
```

**Legenda:** PK = chave primária; UK = valor único; FK = chave estrangeira declarada no SQL. O SQLite declara formalmente as referências de `movimentacoes.lote_id` e `registros_ovos.lote_id` a `lotes.id`. As ligações via `usuario_id` representam o relacionamento lógico usado pela aplicação; no `schema.sql`, esses campos **não têm uma restrição `FOREIGN KEY` explícita**. A tabela técnica `avidata_migracoes` registra operações de migração e não participa do fluxo principal do criatório.

## Descrição das entidades

| Tabela | Finalidade |
| --- | --- |
| `usuarios` | Contas do sistema, com e-mail único e senha armazenada como hash. |
| `lotes` | Cadastro dos lotes e suas quantidades de aves. |
| `movimentacoes` | Histórico de entradas e saídas associado aos lotes. |
| `registros_ovos` | Registros de quantidade de ovos coletados por lote e data. |
| `gastos` | Despesas do criatório, com valor em centavos e campos complementares opcionais. |
| `avidata_migracoes` | Controle técnico de migrações do banco. |

## Regras e relacionamentos principais

- Cada usuário pode ter vários lotes, gastos, registros de ovos e movimentações.
- Um lote pode ter vários registros de ovos e várias movimentações.
- O e-mail em `usuarios` e o código em `lotes` devem ser únicos.
- Em `lotes` e `registros_ovos`, a quantidade não pode ser negativa; em `movimentacoes`, deve ser maior que zero.
- A movimentação tem tipo `Entrada` ou `Saída`.
- Os gastos são armazenados em `valor_centavos` para evitar erros de precisão monetária.
- A aplicação filtra consultas e alterações por `usuario_id`, separando os dados das contas.

## Implementação

- Script de criação: [`../db/schema.sql`](../db/schema.sql)
- Dados fictícios para demonstração: [`../db/seed.sql`](../db/seed.sql)
- Aplicação: [`../app_usuarios.py`](../app_usuarios.py)

Este documento descreve a estrutura do banco utilizada no MVP acadêmico. Não contém registros pessoais nem credenciais reais.
