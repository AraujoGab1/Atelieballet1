import os
import json
import sqlite3
from flask import Flask, render_template, request, redirect, session, flash, url_for

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'mabel-ballet-secret-2025')

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH  = os.path.join(BASE_DIR, 'database.db')

# ─── Banco de Dados ───────────────────────────────────────

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def criar_banco():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS usuarios (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT UNIQUE,
        senha TEXT
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS produtos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nome TEXT, preco REAL, quantidade INTEGER, categoria TEXT
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS clientes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nome TEXT, contato TEXT
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS vendas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        cliente TEXT, produto TEXT, quantidade INTEGER, total REAL
    )''')
    # Usuário padrão
    c.execute("INSERT OR IGNORE INTO usuarios (email, senha) VALUES ('admin@gmail.com', '123')")
    conn.commit()
    conn.close()

# ─── Autenticação ─────────────────────────────────────────

@app.route('/')
def raiz():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'usuario' in session:
        return redirect(url_for('dashboard'))
    erro = None
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        senha = request.form.get('senha', '').strip()
        conn = get_db()
        user = conn.execute(
            "SELECT * FROM usuarios WHERE email=? AND senha=?", (email, senha)
        ).fetchone()
        conn.close()
        if user:
            session['usuario'] = email
            return redirect(url_for('dashboard'))
        erro = 'E-mail ou senha incorretos.'
    return render_template('login.html', erro=erro)

@app.route('/sair')
def sair():
    session.clear()
    return redirect(url_for('login'))

def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'usuario' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

# ─── Dashboard ────────────────────────────────────────────

@app.route('/dashboard')
@login_required
def dashboard():
    conn = get_db()
    total_produtos  = conn.execute("SELECT COUNT(*) FROM produtos").fetchone()[0]
    total_clientes  = conn.execute("SELECT COUNT(*) FROM clientes").fetchone()[0]
    total_vendas    = conn.execute("SELECT COUNT(*) FROM vendas").fetchone()[0]
    receita_total   = conn.execute("SELECT COALESCE(SUM(total),0) FROM vendas").fetchone()[0]
    estoque_baixo   = conn.execute("SELECT COUNT(*) FROM produtos WHERE quantidade <= 3").fetchone()[0]
    ultimas_vendas  = conn.execute("SELECT * FROM vendas ORDER BY id DESC LIMIT 5").fetchall()
    conn.close()
    return render_template('dashboard.html',
        total_produtos=total_produtos,
        total_clientes=total_clientes,
        total_vendas=total_vendas,
        receita_total=receita_total,
        estoque_baixo=estoque_baixo,
        ultimas_vendas=ultimas_vendas,
        usuario=session.get('usuario')
    )

# ─── Produtos ─────────────────────────────────────────────

@app.route('/produtos')
@login_required
def produtos():
    conn = get_db()
    lista = conn.execute("SELECT * FROM produtos ORDER BY id DESC").fetchall()
    graf_estoque = conn.execute("SELECT nome, quantidade FROM produtos ORDER BY quantidade DESC").fetchall()
    graf_categoria = conn.execute("SELECT categoria, COUNT(*) as total FROM produtos GROUP BY categoria").fetchall()
    conn.close()
    return render_template('produtos.html', produtos=lista, usuario=session.get('usuario'),
        graf_estoque_labels=[r['nome'] for r in graf_estoque],
        graf_estoque_valores=[r['quantidade'] for r in graf_estoque],
        graf_categoria_labels=[r['categoria'] or 'Sem categoria' for r in graf_categoria],
        graf_categoria_valores=[r['total'] for r in graf_categoria],
    )

@app.route('/cadastrar_produto', methods=['POST'])
@login_required
def cadastrar_produto():
    nome       = request.form.get('nome', '').strip()
    preco      = request.form.get('preco', '0')
    quantidade = request.form.get('quantidade', '0')
    categoria  = request.form.get('categoria', '').strip()
    if nome:
        conn = get_db()
        conn.execute(
            "INSERT INTO produtos (nome, preco, quantidade, categoria) VALUES (?,?,?,?)",
            (nome, float(preco), int(quantidade), categoria)
        )
        conn.commit()
        conn.close()
        flash(f'Produto "{nome}" cadastrado com sucesso!', 'success')
    return redirect(url_for('produtos'))

@app.route('/excluir_produto/<int:pid>')
@login_required
def excluir_produto(pid):
    conn = get_db()
    conn.execute("DELETE FROM produtos WHERE id=?", (pid,))
    conn.commit()
    conn.close()
    flash('Produto excluído.', 'info')
    return redirect(url_for('produtos'))

# ─── Clientes ─────────────────────────────────────────────

@app.route('/clientes')
@login_required
def clientes():
    conn = get_db()
    lista = conn.execute("SELECT * FROM clientes ORDER BY id DESC").fetchall()
    graf_compras = conn.execute("SELECT cliente, COUNT(*) as total FROM vendas GROUP BY cliente ORDER BY total DESC").fetchall()
    graf_receita = conn.execute("SELECT cliente, SUM(total) as receita FROM vendas GROUP BY cliente ORDER BY receita DESC").fetchall()
    conn.close()
    return render_template('clientes.html', clientes=lista, usuario=session.get('usuario'),
        graf_compras_labels=[r['cliente'] for r in graf_compras],
        graf_compras_valores=[r['total'] for r in graf_compras],
        graf_receita_labels=[r['cliente'] for r in graf_receita],
        graf_receita_valores=[r['receita'] for r in graf_receita],
    )

@app.route('/cadastrar_cliente', methods=['POST'])
@login_required
def cadastrar_cliente():
    nome    = request.form.get('nome', '').strip()
    contato = request.form.get('contato', '').strip()
    if nome:
        conn = get_db()
        conn.execute("INSERT INTO clientes (nome, contato) VALUES (?,?)", (nome, contato))
        conn.commit()
        conn.close()
        flash(f'Cliente "{nome}" cadastrado!', 'success')
    return redirect(url_for('clientes'))

@app.route('/excluir_cliente/<int:cid>')
@login_required
def excluir_cliente(cid):
    conn = get_db()
    conn.execute("DELETE FROM clientes WHERE id=?", (cid,))
    conn.commit()
    conn.close()
    flash('Cliente excluído.', 'info')
    return redirect(url_for('clientes'))

# ─── Vendas ───────────────────────────────────────────────

@app.route('/vendas')
@login_required
def vendas():
    conn = get_db()
    lista_vendas   = conn.execute("SELECT * FROM vendas ORDER BY id DESC").fetchall()
    lista_clientes = conn.execute("SELECT * FROM clientes ORDER BY nome").fetchall()
    lista_produtos = conn.execute("SELECT * FROM produtos ORDER BY nome").fetchall()
    receita_produto = conn.execute("SELECT produto, SUM(total) as receita FROM vendas GROUP BY produto").fetchall()
    vendas_cliente  = conn.execute("SELECT cliente, COUNT(*) as total FROM vendas GROUP BY cliente").fetchall()
    conn.close()
    return render_template('vendas.html',
        vendas=lista_vendas,
        clientes=lista_clientes,
        produtos=lista_produtos,
        usuario=session.get('usuario'),
        graf_receita_labels=[r['produto'] for r in receita_produto],
        graf_receita_valores=[r['receita'] for r in receita_produto],
        graf_clientes_labels=[r['cliente'] for r in vendas_cliente],
        graf_clientes_valores=[r['total'] for r in vendas_cliente],
    )

@app.route('/registrar_venda', methods=['POST'])
@login_required
def registrar_venda():
    cliente_id  = request.form.get('cliente')
    produto_id  = request.form.get('produto')
    quantidade  = int(request.form.get('quantidade', 1))
    conn = get_db()
    cliente = conn.execute("SELECT nome FROM clientes WHERE id=?", (cliente_id,)).fetchone()
    produto = conn.execute("SELECT nome, preco, quantidade FROM produtos WHERE id=?", (produto_id,)).fetchone()
    if cliente and produto:
        if produto['quantidade'] < quantidade:
            flash('Estoque insuficiente para essa venda.', 'error')
        else:
            total = produto['preco'] * quantidade
            conn.execute(
                "INSERT INTO vendas (cliente, produto, quantidade, total) VALUES (?,?,?,?)",
                (cliente['nome'], produto['nome'], quantidade, total)
            )
            conn.execute(
                "UPDATE produtos SET quantidade = quantidade - ? WHERE id=?",
                (quantidade, produto_id)
            )
            conn.commit()
            flash('Venda registrada com sucesso!', 'success')
    conn.close()
    return redirect(url_for('vendas'))

# ─── Estoque ──────────────────────────────────────────────

@app.route('/estoque')
@login_required
def estoque():
    conn = get_db()
    lista = conn.execute("SELECT * FROM produtos ORDER BY quantidade ASC").fetchall()
    conn.close()
    return render_template('estoque.html', produtos=lista, usuario=session.get('usuario'))

@app.route('/atualizar_estoque', methods=['POST'])
@login_required
def atualizar_estoque():
    pid        = request.form.get('produto_id')
    quantidade = request.form.get('quantidade', 0)
    conn = get_db()
    conn.execute("UPDATE produtos SET quantidade=? WHERE id=?", (int(quantidade), pid))
    conn.commit()
    conn.close()
    flash('Estoque atualizado!', 'success')
    return redirect(url_for('estoque'))


    
# ─── Init ─────────────────────────────────────────────────

criar_banco()

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
