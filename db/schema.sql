-- AviData - Sistema de Gestao de Pequenos Criatorios
-- Esquema SQLite baseado na estrutura real de avidata.db (03/12/2026).
-- Para criar um banco novo; nao executa alteracoes no banco existente.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS usuarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    senha_hash TEXT NOT NULL,
    criado_em TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS lotes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo TEXT NOT NULL UNIQUE,
    tipo_ave TEXT NOT NULL,
    quantidade INTEGER NOT NULL CHECK (quantidade >= 0),
    data_entrada TEXT NOT NULL,
    situacao TEXT NOT NULL DEFAULT 'Ativo',
    usuario_id INTEGER
);

CREATE TABLE IF NOT EXISTS registros_ovos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lote_id INTEGER NOT NULL,
    data_coleta TEXT NOT NULL,
    quantidade INTEGER NOT NULL CHECK (quantidade >= 0),
    observacoes TEXT,
    usuario_id INTEGER,
    FOREIGN KEY (lote_id) REFERENCES lotes(id)
);

CREATE TABLE IF NOT EXISTS movimentacoes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lote_id INTEGER NOT NULL,
    data_movimentacao TEXT NOT NULL,
    tipo TEXT NOT NULL CHECK (tipo IN ('Entrada', 'Saída')),
    quantidade INTEGER NOT NULL CHECK (quantidade > 0),
    motivo TEXT,
    criado_em TEXT DEFAULT CURRENT_TIMESTAMP,
    usuario_id INTEGER,
    FOREIGN KEY (lote_id) REFERENCES lotes(id)
);

CREATE TABLE IF NOT EXISTS gastos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    data_gasto TEXT NOT NULL,
    categoria TEXT NOT NULL,
    descricao TEXT NOT NULL,
    valor_centavos INTEGER NOT NULL CHECK (valor_centavos > 0),
    criado_em TEXT DEFAULT CURRENT_TIMESTAMP,
    quantidade REAL,
    unidade_medida TEXT,
    valor_unitario_centavos INTEGER,
    fornecedor TEXT,
    usuario_id INTEGER
);

-- Tabela tecnica que registra migracoes executadas no banco.
CREATE TABLE IF NOT EXISTS avidata_migracoes (
    codigo TEXT PRIMARY KEY,
    executada_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    usuario_original_id INTEGER NOT NULL
);
