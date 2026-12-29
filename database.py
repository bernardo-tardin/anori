import sqlite3, os, sys

def get_app_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))

BASE_DIR = get_app_dir()
DB_PATH  = os.path.join(BASE_DIR, "data", "ANORI.db")
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

def get_db():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn

def init_db():
    conn = get_db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS revendedoras (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL, telefone TEXT, endereco TEXT,
            ativa INTEGER DEFAULT 1,
            criada_em TEXT DEFAULT (datetime('now','localtime'))
        );
        CREATE TABLE IF NOT EXISTS produtos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL, descricao TEXT,
            preco_custo REAL DEFAULT 0, preco_venda REAL DEFAULT 0,
            stock INTEGER DEFAULT 0, ativo INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS kits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            numero TEXT NOT NULL,
            ativo INTEGER DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS kit_itens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kit_id INTEGER NOT NULL,
            produto_id INTEGER NOT NULL,
            qtd INTEGER DEFAULT 1,
            FOREIGN KEY (kit_id) REFERENCES kits(id),
            FOREIGN KEY (produto_id) REFERENCES produtos(id)
        );

        CREATE TABLE IF NOT EXISTS notas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        numero TEXT UNIQUE NOT NULL,
        revendedora_id INTEGER NOT NULL,
        status TEXT DEFAULT 'emitida',
        data_emissao TEXT DEFAULT (datetime('now','localtime')),
        data_fechamento TEXT,
        observacoes TEXT,
        total_enviado REAL DEFAULT 0,
        total_vendido REAL DEFAULT 0,
        valor_comissao REAL DEFAULT 0,  -- NOVO: 30%
        valor_receber REAL DEFAULT 0,   -- NOVO: 70%
        FOREIGN KEY (revendedora_id) REFERENCES revendedoras(id)
    );
        CREATE TABLE IF NOT EXISTS nota_itens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nota_id INTEGER NOT NULL, produto_id INTEGER NOT NULL,
            qtd_enviada INTEGER DEFAULT 0, qtd_vendida INTEGER DEFAULT 0,
            qtd_devolvida INTEGER DEFAULT 0, preco_venda REAL DEFAULT 0,
            confirmado INTEGER DEFAULT 0,
            FOREIGN KEY (nota_id) REFERENCES notas(id),
            FOREIGN KEY (produto_id) REFERENCES produtos(id)
        );
        CREATE TABLE IF NOT EXISTS config (
            chave TEXT PRIMARY KEY, valor TEXT
        );

        CREATE TABLE IF NOT EXISTS fluxo_caixa (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tipo TEXT NOT NULL,  -- 'receita' ou 'despesa'
            descricao TEXT NOT NULL,
            valor REAL DEFAULT 0,
            data TEXT DEFAULT (datetime('now','localtime'))
        );

        INSERT OR IGNORE INTO config VALUES ('mobile_pin','1234');
    """)
    conn.commit(); conn.close()

def get_config(chave, default=""):
    db = get_db()
    r = db.execute("SELECT valor FROM config WHERE chave=?", (chave,)).fetchone()
    db.close()
    return r["valor"] if r else default

def set_config(chave, valor):
    db = get_db()
    db.execute("INSERT OR REPLACE INTO config VALUES (?,?)", (chave, valor))
    db.commit(); db.close()