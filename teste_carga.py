import random
import time
# Em vez de adivinhar o caminho, importamos a ligação direta do teu sistema!
from database import get_db, init_db

print("A ligar à base de dados oficial do ANORI...")
init_db()  # Garante que a tabela existe

db = get_db()
cur = db.cursor()

QTD = 2000
print(f"A injetar {QTD} produtos... Por favor aguarde.")
inicio = time.time()

for i in range(1, QTD + 1):
    nome = f"Produto Carga {i}"
    desc = "Descrição de teste para validar o peso da interface gráfica no Mac..."
    custo = 10.0
    venda = 20.0
    stock = 50
    
    cur.execute("""
        INSERT INTO produtos (nome, descricao, preco_custo, preco_venda, stock) 
        VALUES (?, ?, ?, ?, ?)
    """, (nome, desc, custo, venda, stock))

db.commit()
db.close()

fim = time.time()
print(f"Feito! {QTD} produtos injetados em {fim - inicio:.2f} segundos.")