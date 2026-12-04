-- Aplicar uma única vez ao banco existente, após backup. Não altera clientes existentes.
CREATE TABLE conta_acesso (
  id_cliente INT PRIMARY KEY,
  senha_hash VARCHAR(255) NOT NULL,
  perfil ENUM('cliente', 'administrador') NOT NULL DEFAULT 'cliente',
  FOREIGN KEY (id_cliente) REFERENCES cliente(id)
);
CREATE TABLE sessao_acesso (
  token_hash CHAR(64) PRIMARY KEY,
  id_cliente INT NOT NULL,
  expira_em DATETIME NOT NULL,
  criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX (id_cliente),
  FOREIGN KEY (id_cliente) REFERENCES conta_acesso(id_cliente) ON DELETE CASCADE
);
CREATE TABLE recuperacao_acesso (
  token_hash CHAR(64) PRIMARY KEY,
  id_cliente INT NOT NULL,
  expira_em DATETIME NOT NULL,
  INDEX (id_cliente),
  FOREIGN KEY (id_cliente) REFERENCES conta_acesso(id_cliente) ON DELETE CASCADE
);
