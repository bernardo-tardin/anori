from flask import Flask, render_template_string, request, session, redirect, url_for
from database import get_db, get_config
from datetime import datetime
import logging
logging.getLogger("werkzeug").setLevel(logging.ERROR)

flask_app = Flask(__name__)
flask_app.secret_key = "revendas-ctk-2024"

# ── Mobile PIN login ──────────────────────────────────────────────────────────
LOGIN_HTML = """<!DOCTYPE html><html lang="pt-BR">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1">
<title>Acesso</title>
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;
     background:#0d0d0d;color:#f0f0f0;min-height:100vh;
     display:flex;align-items:center;justify-content:center;padding:20px}
.card{background:#1a1a1a;border:1px solid #2a2a2a;border-radius:20px;
      padding:40px 28px;width:100%;max-width:340px;text-align:center}
.icon{font-size:2.8rem;margin-bottom:14px}
h1{font-size:1.15rem;font-weight:700;margin-bottom:4px}
.sub{font-size:.82rem;color:#666;margin-bottom:28px}
.pins{display:flex;gap:12px;justify-content:center;margin-bottom:24px}
.pin{width:54px;height:62px;background:#111;border:2px solid #2a2a2a;
     border-radius:12px;font-size:1.5rem;font-weight:700;text-align:center;
     color:#f0f0f0;outline:none;transition:border .15s}
.pin:focus{border-color:#6366f1}
.btn{width:100%;padding:15px;border-radius:12px;border:none;
     background:#6366f1;color:#fff;font-size:1rem;font-weight:700;
     cursor:pointer;font-family:inherit;transition:opacity .15s}
.btn:active{opacity:.8}
.err{background:#2a1111;border:1px solid #7f1d1d;color:#f87171;
     border-radius:10px;padding:10px;font-size:.82rem;margin-bottom:16px}
</style></head><body>
<div class="card">
  <div class="icon">🔒</div>
  <h1>Acesso Restrito</h1>
  <div class="sub">Introduza o PIN de 4 dígitos</div>
  {% if error %}<div class="err">PIN incorreto. Tente novamente.</div>{% endif %}
  <form method="POST">
    <input type="hidden" name="next" value="{{ next }}">
    <div class="pins">
      {% for i in range(1,5) %}
      <input class="pin" type="password" inputmode="numeric" maxlength="1"
             name="d{{ i }}" {% if i==1 %}autofocus{% endif %}>
      {% endfor %}
    </div>
    <button class="btn" type="submit">Entrar →</button>
  </form>
</div>
<script>
const pins=document.querySelectorAll('.pin');
pins.forEach((p,i)=>{
  p.addEventListener('input',()=>{if(p.value&&i<3)pins[i+1].focus();});
  p.addEventListener('keydown',e=>{if(e.key==='Backspace'&&!p.value&&i>0)pins[i-1].focus();});
});
</script></body></html>"""

CONFIRMED_HTML = """<!DOCTYPE html><html lang="pt-BR">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1">
<title>Confirmado</title>
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;
     background:#0d0d0d;color:#f0f0f0;min-height:100vh;
     display:flex;align-items:center;justify-content:center;padding:20px}
.card{background:#1a1a1a;border:1px solid #2a2a2a;border-radius:20px;
      padding:40px 28px;width:100%;max-width:360px;text-align:center}
.icon{font-size:4rem;margin-bottom:16px}
h1{font-size:1.3rem;font-weight:700;color:#22c55e;margin-bottom:8px}
.sub{font-size:.875rem;color:#666;line-height:1.6;margin-bottom:24px}
.info{background:#111;border-radius:12px;padding:16px;margin-bottom:20px;text-align:left}
.row{display:flex;justify-content:space-between;padding:5px 0;
     border-bottom:1px solid #2a2a2a}
.row:last-child{border-bottom:none}
.lbl{font-size:.78rem;color:#666}
.val{font-size:.82rem;font-weight:600}
.notice{background:#0c1a2e;border:1px solid #1e3a8a;border-radius:12px;
        padding:16px;font-size:.82rem;color:#93c5fd;line-height:1.6;text-align:left}
</style></head><body>
<div class="card">
  <div class="icon">✅</div>
  <h1>Pedido Confirmado!</h1>
  <div class="sub">Recebimento registado com sucesso.</div>
  <div class="info">
    <div class="row"><span class="lbl">Nota</span><span class="val">{{ nota.numero }}</span></div>
    <div class="row"><span class="lbl">Revendedora</span><span class="val">{{ rev.nome }}</span></div>
    <div class="row"><span class="lbl">Total enviado</span><span class="val">€ {{ "%.2f"|format(nota.total_enviado) }}</span></div>
    <div class="row"><span class="lbl">Confirmado em</span><span class="val">{{ now }}</span></div>
  </div>
  <div class="notice">
    📱 <strong>Guarde este ecrã.</strong><br><br>
    Quando regressar para o retorno, volte a abrir o QR Code da nota para registar o que vendeu e fechar a nota.
  </div>
</div></body></html>"""

MOBILE_HTML = """<!DOCTYPE html><html lang="pt-BR">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1">
<title>{{ titulo }}</title>
<style>
:root{--bg:#0d0d0d;--s:#1a1a1a;--b:#2a2a2a;--t:#f0f0f0;--m:#666;
      --ac:#6366f1;--ok:#22c55e;--wa:#f59e0b}
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;
     background:var(--bg);color:var(--t);min-height:100vh}
.hdr{background:linear-gradient(135deg,#312e81,#6366f1);
     padding:20px 16px;text-align:center}
.hdr h1{font-size:1.05rem;font-weight:700;letter-spacing:.02em}
.hdr p{font-size:.75rem;opacity:.75;margin-top:3px}
.badge{display:inline-block;padding:3px 12px;border-radius:99px;
       font-size:.65rem;font-weight:700;margin-top:8px;letter-spacing:.06em}
.b-emitida{background:rgba(99,102,241,.25);color:#a5b4fc}
.b-confirmada{background:rgba(34,197,94,.2);color:#86efac}
.b-retorno{background:rgba(245,158,11,.2);color:#fcd34d}
.b-fechada{background:rgba(156,163,175,.15);color:#d1d5db}
.infobox{background:var(--s);border:1px solid var(--b);border-radius:14px;
         margin:14px;padding:14px}
.irow{display:flex;justify-content:space-between;padding:6px 0;border-bottom:1px solid var(--b)}
.irow:last-child{border-bottom:none}
.il{font-size:.72rem;color:var(--m)}.iv{font-size:.83rem;font-weight:600}
.sec{font-size:.65rem;font-weight:700;letter-spacing:.1em;text-transform:uppercase;
     color:var(--m);margin:14px 14px 8px}
.card{background:var(--s);border:1px solid var(--b);border-radius:14px;
      margin:0 14px 10px;padding:14px}
.ctop{display:flex;justify-content:space-between;margin-bottom:8px}
.cname{font-weight:600;font-size:.88rem}
.cprice{font-size:.78rem;color:#818cf8}
.tags{display:flex;gap:6px;flex-wrap:wrap}
.tag{background:var(--bg);border-radius:6px;padding:2px 8px;
     font-size:.7rem;color:var(--m)}
.tag b{color:var(--t)}
.tag.ok{color:var(--ok)}.tag.pend{color:var(--wa)}
.cbtn{width:100%;padding:10px;border-radius:10px;border:none;
      font-size:.83rem;font-weight:600;cursor:pointer;margin-top:10px;
      font-family:inherit;background:#1c1c3a;color:#a5b4fc;transition:all .15s}
.cbtn.done{background:rgba(34,197,94,.15);color:var(--ok)}
.rrow{display:flex;gap:8px;margin-top:10px;align-items:center}
.rinp{width:50px;border:none;background:transparent;color:var(--t);
      font-size:1.1rem;font-weight:bold;text-align:center;font-family:inherit}
/* Remove setas do input number */
input::-webkit-outer-spin-button, input::-webkit-inner-spin-button {
  -webkit-appearance: none; margin: 0;
}
input[type=number] { -moz-appearance: textfield; }

.bbar{position:fixed;bottom:0;left:0;right:0;background:rgba(13,13,13,.95);
      backdrop-filter:blur(10px);border-top:1px solid var(--b);padding:12px 14px;z-index:10}
.pb{padding-bottom:80px}
.mbtn{width:100%;padding:15px;border-radius:12px;border:none;
      font-size:.95rem;font-weight:700;cursor:pointer;font-family:inherit;
      background:#6366f1;color:#fff}
.mbtn:active{opacity:.85}
.mbtn.green{background:#16a34a}
.suc{text-align:center;padding:52px 20px}
.suc-icon{font-size:3.5rem;margin-bottom:14px}
.suc-title{font-size:1.2rem;font-weight:700;color:var(--ok)}
.suc-sub{color:var(--m);margin-top:7px;font-size:.84rem}

.alert{background:#0c1a2e;border:1px solid #1e3a8a;color:#93c5fd;
       border-radius:10px;padding:10px 14px;margin:8px 14px;font-size:.78rem}

.qty-btn {
    background: #2a2a2a;
    color: white;
    border: none;
    border-radius: 6px;
    width: 32px;
    height: 32px;
    font-weight: bold;
    cursor: pointer;
    user-select: none;
}
.qty-btn:active { background: #6366f1; }
</style></head><body>
<div class="hdr">
  <h1>{{ titulo }}</h1>
  <p>Nota № {{ nota.numero }}</p>
  <span class="badge b-{{ nota.status }}">{{ nota.status.upper() }}</span>
</div>
<div class="infobox">
  <div class="irow"><span class="il">Revendedora</span><span class="iv">{{ rev.nome }}</span></div>
  <div class="irow"><span class="il">Total vendido</span><span class="iv">€ {{ "%.2f"|format(nota.total_vendido or 0) }}</span></div>
  <div class="irow"><span class="il" style="color:var(--ok)">Comissão (30%)</span>
    <span class="iv" style="color:var(--ok)">€ {{ "%.2f"|format((nota.total_vendido or 0) * 0.3) }}</span>
  </div>
  <div class="irow"><span class="il">Valor a receber</span>
    <span class="iv" style="color:var(--ac)">€ {{ "%.2f"|format((nota.total_vendido or 0) * 0.7) }}</span>
  </div>
</div>

{% if sucesso %}
<div class="suc"><div class="suc-icon">✅</div>
  <div class="suc-title">{{ sucesso }}</div>
  <div class="suc-sub">Dados registados no sistema.</div>
</div>
{% else %}
<div class="sec">{{ itens|length }} itens</div>
<div class="pb">
{% for it in itens %}
<div class="card">
  <div class="ctop"><span class="cname">{{ it.pnome }}</span>
  <span class="cprice">€ {{ "%.2f"|format(it.preco_venda) }}</span></div>
  <div class="tags">
    <span class="tag">Enviado: <b>{{ it.qtd_enviada }}</b></span>
    {% if modo=='confirmar' %}
    <span class="tag {% if it.confirmado %}ok{% else %}pend{% endif %}">
      {% if it.confirmado %}✓ OK{% else %}Pendente{% endif %}</span>
    {% endif %}
    {% if modo=='retorno' %}
    <span class="tag">Vendido: <b>{{ it.qtd_vendida }}</b></span>
    <span class="tag">Devolvido: <b>{{ it.qtd_devolvida }}</b></span>
    {% endif %}
  </div>
  
  {% if modo=='confirmar' and nota.status=='emitida' %}
<form method="POST" action="/m/{{ nota.id }}/conf_item" class="rrow">
    <input type="hidden" name="iid" value="{{ it.id }}">
    <div style="display:flex; align-items:center; gap:5px; background:var(--bg); border-radius:10px; padding:5px;">
        <button type="button" class="qty-btn" onclick="changeQty('input-{{ it.id }}', -1, 9999, true)">-</button>
        <input class="rinp" type="number" id="input-{{ it.id }}" name="qtd_recebida" value="{{ it.qtd_enviada }}" readonly>
        <button type="button" class="qty-btn" onclick="changeQty('input-{{ it.id }}', 1, 9999, true)">+</button>
    </div>
    <button class="cbtn {% if it.confirmado %}done{% endif %}" style="width:auto; margin:0; padding:8px 15px;" type="submit">
      {% if it.confirmado %}✓{% else %}OK{% endif %}
    </button>
</form>
{% endif %}

  {% if modo=='retorno' and nota.status in ['confirmada','retorno'] %}
<form method="POST" action="/m/{{ nota.id }}/ret_item" class="rrow">
    <input type="hidden" name="iid" value="{{ it.id }}">
    
    {% if it.qtd_vendida is not none and it.id|string in session.get('editados', []) %}
        <span style="flex:1; font-size:.85rem; color:var(--ok); font-weight:bold;">Vendido: {{ it.qtd_vendida }} un.</span>
        <button type="submit" name="edit" value="1" class="cbtn" style="width:auto; padding:5px 10px; background:transparent; border:1px solid var(--b); font-size:0.7rem;">Editar</button>
    {% else %}
        <span style="flex:1; font-size:.72rem; color:var(--m)">Vendido:</span>
        <div style="display:flex; align-items:center; gap:5px; background:var(--bg); border-radius:10px; padding:5px;">
            <button type="button" class="qty-btn" onclick="changeQty('input-{{ it.id }}', -1, {{ it.qtd_enviada }}, false)">-</button>
            <input class="rinp" type="number" id="input-{{ it.id }}" name="qtd" value="{{ it.qtd_vendida or 0 }}" readonly>
            <button type="button" class="qty-btn" onclick="changeQty('input-{{ it.id }}', 1, {{ it.qtd_enviada }}, false)">+</button>
        </div>
        <button class="cbtn done" style="width:auto; padding:8px 15px; margin:0" type="submit">OK</button>
    {% endif %}
</form>
{% endif %}
</div>
{% endfor %}
</div>

{% if modo=='confirmar' and nota.status=='emitida' %}
<div class="bbar">
  <form method="POST" action="/m/{{ nota.id }}/conf_tudo">
    <button class="mbtn" type="submit">✅ Confirmar Todos os Itens</button>
  </form>
</div>
{% endif %}

{% if modo=='retorno' and nota.status in ['confirmada','retorno'] %}
<div class="bbar">
  <form method="POST" action="/m/{{ nota.id }}/fechar">
    <button class="mbtn green" type="submit">💰 Fechar Nota e Registar Vendas</button>
  </form>
</div>
{% endif %}
{% endif %}

<script>
function changeQty(inputId, delta, maxVal, isConfirmation) {
    const input = document.getElementById(inputId);
    if (!input) return;
    let newVal = parseInt(input.value) + delta;
    
    if (isConfirmation) {
        // Na confirmação, apenas garantimos que não é negativo
        if (newVal >= 0) input.value = newVal;
    } else {
        // No retorno, garantimos que fica entre 0 e o que foi enviado
        if (newVal >= 0 && newVal <= maxVal) {
            input.value = newVal;
        }
    }
}
</script>
</body></html>"""

def require_pin(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("mobile_ok"):
            nid = kwargs.get("nota_id","")
            return redirect(url_for("mobile_login", next=f"/m/{nid}"))
        return f(*args, **kwargs)
    return decorated

@flask_app.route("/m/login", methods=["GET","POST"])
def mobile_login():
    next_url = request.args.get("next") or request.form.get("next","")
    error = False
    if request.method == "POST":
        pin = "".join(request.form.get(f"d{i}","") for i in range(1,5))
        if pin == get_config("mobile_pin","1234"):
            session["mobile_ok"] = True
            return redirect(next_url or "/")
        error = True
    return render_template_string(LOGIN_HTML, error=error, next=next_url)

def _get(nid):
    db = get_db()
    nota  = db.execute("SELECT * FROM notas WHERE id=?", (nid,)).fetchone()
    if not nota: db.close(); return None, None, []
    rev   = db.execute("SELECT * FROM revendedoras WHERE id=?", (nota["revendedora_id"],)).fetchone()
    itens = db.execute("""SELECT ni.*,p.nome as pnome FROM nota_itens ni
                          JOIN produtos p ON p.id=ni.produto_id WHERE ni.nota_id=?""", (nid,)).fetchall()
    db.close(); return nota, rev, itens

def _render(nid, msg=None, sucesso=None):
    nota, rev, itens = _get(nid)
    if not nota: return "Nota não encontrada", 404
    modo = "retorno" if nota["status"] in ("confirmada","retorno") else "confirmar"
    titulo = {"emitida":"Confirmar Recebimento","confirmada":"Conferência de Retorno",
              "retorno":"Conferência de Retorno","fechada":"Nota Fechada"}.get(nota["status"],"")
    return render_template_string(MOBILE_HTML, nota=nota, rev=rev, itens=itens,
                                  modo=modo, titulo=titulo, msg=msg, sucesso=sucesso)

@flask_app.route("/m/<int:nota_id>")
@require_pin
def mobile_nota(nota_id): return _render(nota_id)

@flask_app.route("/m/<int:nota_id>/conf_item", methods=["POST"])
@require_pin
def m_conf_item(nota_id):
    iid = request.form["iid"]
    qtd_rec = int(request.form.get("qtd_recebida", 0))
    db = get_db()
    
    db.execute("UPDATE nota_itens SET confirmado=1, qtd_enviada=? WHERE id=?", (qtd_rec, iid))
    
    itens = db.execute("SELECT qtd_enviada, preco_venda FROM nota_itens WHERE nota_id=?", (nota_id,)).fetchall()
    novo_total = sum(row["qtd_enviada"] * row["preco_venda"] for row in itens)
    
    db.execute("UPDATE notas SET total_enviado=? WHERE id=?", (novo_total, nota_id))
    
    db.commit(); db.close()
    return _render(nota_id)

@flask_app.route("/m/<int:nota_id>/conf_tudo", methods=["POST"])
@require_pin
def m_conf_tudo(nota_id):
    db = get_db()
    db.execute("UPDATE nota_itens SET confirmado=1 WHERE nota_id=?", (nota_id,))
    db.execute("UPDATE notas SET status='confirmada' WHERE id=?", (nota_id,))
    db.commit(); db.close()
    return redirect(url_for("mobile_success", nota_id=nota_id))

@flask_app.route("/m/<int:nota_id>/ret_item", methods=["POST"])
@require_pin
def m_ret_item(nota_id):
    iid = request.form["iid"]
    is_edit = request.form.get("edit") == "1"
    
    # Gerir lista de editados/registados
    editados = session.get('editados', [])
    if is_edit:
        if str(iid) in editados: editados.remove(str(iid))
        session['editados'] = editados
        return _render(nota_id)

    qtd = int(request.form.get("qtd", 0))
    db = get_db()
    item = db.execute("SELECT * FROM nota_itens WHERE id=?", (iid,)).fetchone()

    # Trava de segurança no backend
    if qtd > item["qtd_enviada"]:
        qtd = item["qtd_enviada"]

    dev = max(0, item["qtd_enviada"] - qtd)
    db.execute("UPDATE nota_itens SET qtd_vendida=?, qtd_devolvida=? WHERE id=?", (qtd, dev, iid))
    
    # Recalcular financeiro
    itens_nota = db.execute("SELECT qtd_vendida, preco_venda FROM nota_itens WHERE nota_id=?", (nota_id,)).fetchall()
    total_v = sum((row["qtd_vendida"] or 0) * row["preco_venda"] for row in itens_nota)
    comissao = total_v * 0.30
    receber  = total_v - comissao
    
    db.execute("""UPDATE notas SET status='retorno', total_vendido=?, 
                  valor_comissao=?, valor_receber=? WHERE id=?""", 
               (total_v, comissao, receber, nota_id))
    db.commit(); db.close()
    
    if str(iid) not in editados:
        editados.append(str(iid))
    session['editados'] = editados
    session.modified = True
    return _render(nota_id)

@flask_app.route("/m/<int:nota_id>/fechar", methods=["POST"])
@require_pin
def m_fechar(nota_id):
    db = get_db()
    itens = db.execute("SELECT * FROM nota_itens WHERE nota_id=?", (nota_id,)).fetchall()
    
    # 1. Calcular o total vendido
    total = sum((i["qtd_vendida"] or 0) * i["preco_venda"] for i in itens)
    
    # 2. Calcular a comissão (30%) e o líquido (70%)
    comissao = total * 0.30
    receber = total - comissao

    # Atualizar o stock com as devoluções
    for i in itens:
        db.execute("UPDATE produtos SET stock=stock+? WHERE id=?", 
                   (i["qtd_devolvida"] or 0, i["produto_id"]))
    
    # 3. Atualizar o estado da Nota
    db.execute("""
        UPDATE notas 
        SET status='fechada', 
            data_fechamento=datetime('now','localtime'), 
            total_vendido=?, 
            valor_comissao=?, 
            valor_receber=? 
        WHERE id=?
    """, (total, comissao, receber, nota_id))
    
    # --- NOVO: Adicionar automaticamente ao Fluxo de Caixa ---
    nota_info = db.execute("SELECT numero FROM notas WHERE id=?", (nota_id,)).fetchone()
    numero_nota = nota_info["numero"] if nota_info else str(nota_id)
    
    data_sql = datetime.now().strftime("%Y-%m-%d")
    desc_caixa = f"Recebimento da Nota {numero_nota}"
    
    db.execute("INSERT INTO fluxo_caixa (tipo, descricao, valor, data) VALUES (?,?,?,?)", 
               ("receita", desc_caixa, receber, data_sql))
    # ---------------------------------------------------------
    
    db.commit()
    db.close()
    
    resumo = f"Nota fechada! A receber: €{receber:.2f}"
    return _render(nota_id, sucesso=resumo)

@flask_app.route("/api/nota/<int:nid>/status")
def api_status(nid):
    from flask import jsonify
    db=get_db()
    n=db.execute("SELECT status,total_vendido FROM notas WHERE id=?", (nid,)).fetchone()
    db.close()
    if not n: return jsonify({"error":"not found"}),404
    return jsonify({"status":n["status"],"total_vendido":n["total_vendido"]})

@flask_app.route("/m/<int:nota_id>/sucesso")
@require_pin
def mobile_success(nota_id):
    nota, rev, itens = _get(nota_id)
    return render_template_string(CONFIRMED_HTML, nota=nota, rev=rev, itens=itens,
                                  now=datetime.now().strftime("%d/%m/%Y %H:%M"))

@flask_app.route("/m/painel")
@require_pin
def m_painel():
    db = get_db()
    # Procura todas as notas que não estão fechadas para o funcionário processar
    notas = db.execute("""
        SELECT n.id, n.numero, r.nome as revendedora, n.status, n.total_enviado
        FROM notas n
        JOIN revendedoras r ON r.id = n.revendedora_id
        WHERE n.status != 'fechada'
        ORDER BY r.nome ASC
    """).fetchall()
    db.close()

    return render_template_string("""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1">
        <title>Painel de Visitas</title>
        <style>
            body { font-family: sans-serif; background: #0d0d0d; color: #f0f0f0; padding: 15px; }
            h2 { color: #6366f1; margin-bottom: 20px; font-size: 1.2rem; }
            .card { 
                background: #1a1a1a; border: 1px solid #2a2a2a; border-radius: 12px; 
                padding: 16px; margin-bottom: 12px; cursor: pointer;
            }
            .card:active { background: #222; }
            .nome { font-weight: bold; font-size: 1rem; margin-bottom: 4px; }
            .info { font-size: 0.85rem; color: #666; display: flex; justify-content: space-between; }
            .status { 
                padding: 2px 8px; border-radius: 4px; font-size: 0.7rem; font-weight: bold;
                text-transform: uppercase;
            }
            .emitida { background: #1e3a8a; color: #3b82f6; }
            .confirmada { background: #14532d; color: #22c55e; }
        </style>
    </head>
    <body>
        <h2>Notas Pendentes</h2>
        {% for n in notas %}
        <div class="card" onclick="window.location.href='/m/{{ n.id }}'">
            <div class="nome">{{ n.revendedora }}</div>
            <div class="info">
                <span>Nota: {{ n.numero }}</span>
                <span class="status {{ n.status }}">{{ n.status }}</span>
            </div>
            <div style="margin-top:8px; font-size:0.9rem; color:#f0f0f0;">
                Enviado: €{{ "%.2f"|format(n.total_enviado) }}
            </div>
        </div>
        {% else %}
        <p style="color:#666; text-align:center;">Nenhuma nota pendente.</p>
        {% endfor %}
    </body>
    </html>
    """, notas=notas)

def run_server(port=5678):
    flask_app.run(host="0.0.0.0", port=port, debug=False, use_reloader=False, threaded=True)