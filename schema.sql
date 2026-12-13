CREATE TABLE IF NOT EXISTS fila_imagens (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    file_id TEXT NOT NULL UNIQUE,
    legenda_original TEXT,
    postado_no_ciclo INTEGER DEFAULT 0,
    criado_em DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS config_bot (
    chave TEXT PRIMARY KEY,
    valor TEXT
);

INSERT OR IGNORE INTO config_bot (chave, valor) VALUES ('last_update_id', '0');
INSERT OR REPLACE INTO config_bot (chave, valor) VALUES ('pausado', '1');
