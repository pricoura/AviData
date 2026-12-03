-- AviData | Dados FICTICIOS para demonstracao (SQLite)
-- Execute SOMENTE em um banco NOVO, apos db/schema.sql.
-- Nao execute no banco pessoal avidata.db.
-- Conta exclusivamente de teste: demo@avidata.example
-- Senha de teste: DemoAviData!2026
-- Credenciais publicas: nunca reutilizar em ambiente de producao.

PRAGMA foreign_keys = ON;
BEGIN TRANSACTION;

-- Usuario demonstrativo: senha armazenada como hash PBKDF2-SHA256.
INSERT OR IGNORE INTO usuarios (nome, email, senha_hash)
VALUES ('Criador Demonstração', 'demo@avidata.example', 'pbkdf2:sha256:600000$1e9615e389537d7c90544b0e$9a835a2db6e628d4750f0e4b905ada7e562c4e2f861310dd49cc9a6039170265');

-- Lotes ficticios do usuario demonstrativo.
INSERT OR IGNORE INTO lotes (usuario_id, codigo, tipo_ave, quantidade, data_entrada, situacao)
SELECT id, 'DEMO-LT01', 'Galinhas poedeiras', 20, '2026-12-01', 'Ativo'
FROM usuarios WHERE email = 'demo@avidata.example';

INSERT OR IGNORE INTO lotes (usuario_id, codigo, tipo_ave, quantidade, data_entrada, situacao)
SELECT id, 'DEMO-LT02', 'Galinhas-d’angola', 8, '2026-12-02', 'Ativo'
FROM usuarios WHERE email = 'demo@avidata.example';

-- Movimentacao de teste (registrada no lote DEMO-LT01).
INSERT INTO movimentacoes
    (lote_id, usuario_id, data_movimentacao, tipo, quantidade, motivo)
SELECT l.id, u.id, '2026-12-02', 'Entrada', 2, 'Exemplo: aquisicao de aves'
FROM lotes AS l JOIN usuarios AS u ON u.id = l.usuario_id
WHERE u.email = 'demo@avidata.example' AND l.codigo = 'DEMO-LT01'
  AND NOT EXISTS (
    SELECT 1 FROM movimentacoes AS m
    WHERE m.lote_id = l.id AND m.usuario_id = u.id
      AND m.data_movimentacao = '2026-12-02'
      AND m.tipo = 'Entrada' AND m.motivo = 'Exemplo: aquisicao de aves'
  );

-- Producao de ovos ficticia.
INSERT INTO registros_ovos (lote_id, usuario_id, data_coleta, quantidade, observacoes)
SELECT l.id, u.id, '2026-12-02', 12, 'Dados ficticios para avaliacao'
FROM lotes AS l JOIN usuarios AS u ON u.id = l.usuario_id
WHERE u.email = 'demo@avidata.example' AND l.codigo = 'DEMO-LT01'
  AND NOT EXISTS (
    SELECT 1 FROM registros_ovos AS r
    WHERE r.lote_id = l.id AND r.usuario_id = u.id
      AND r.data_coleta = '2026-12-02'
      AND r.observacoes = 'Dados ficticios para avaliacao'
  );

-- Gastos ficticios; valores em centavos (R$ 85,00).
INSERT INTO gastos
    (usuario_id, data_gasto, categoria, descricao, valor_centavos,
     quantidade, unidade_medida, valor_unitario_centavos, fornecedor)
SELECT u.id, '2026-12-02', 'Alimentação', 'Ração de teste', 8500,
       1, 'saco', 8500, 'Fornecedor ficticio'
FROM usuarios AS u
WHERE u.email = 'demo@avidata.example'
  AND NOT EXISTS (
    SELECT 1 FROM gastos AS g
    WHERE g.usuario_id = u.id AND g.data_gasto = '2026-12-02'
      AND g.descricao = 'Ração de teste'
  );

COMMIT;
