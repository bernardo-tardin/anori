"""
Gestão de Revendedoras — CustomTkinter (visual flat/moderno)
Fixes: pesquisa funcional, PIN mobile, QR sem URL, ecrã intermédio,
lazy loading, janelas rápidas, kits de produtos e fluxo de caixa.
"""

import customtkinter as ctk
from tkinter import messagebox
import threading, os, sys, webbrowser, tempfile, socket, re
from datetime import datetime
import logging      
import traceback
import matplotlib
matplotlib.use("Agg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from database import get_db, init_db
from server import run_server

# ══════════════════════════════════════════════════════════════════════════════
# SISTEMA DE LOGS DE ERROS
# ══════════════════════════════════════════════════════════════════════════════
HOME = os.path.expanduser("~")
BASE_DIR = os.path.join(HOME, "Documents", "ANORI_log")
os.makedirs(BASE_DIR, exist_ok=True)
LOG_FILE = os.path.join(BASE_DIR, "erros.log")

logging.basicConfig(
    filename=LOG_FILE,
    level=logging.ERROR,
    format="%(asctime)s - %(levelname)s - %(message)s",
    datefmt="%d/%m/%Y %H:%M:%S"
)

def log_uncaught_exceptions(ex_cls, ex, tb):
    texto_erro = "".join(traceback.format_exception(ex_cls, ex, tb))
    logging.error(f"Erro Crítico de Sistema:\n{texto_erro}\n" + "-"*50)

sys.excepthook = log_uncaught_exceptions

PORT = 5678

def get_local_ip():
    """Descobre o IP local (rede/Wi-Fi) sem qualquer ligação à internet."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

# ── Palette ───────────────────────────────────────────────────────────────────
BG     = "#0d0d0d"
SURF   = "#1a1a1a"
SURF2  = "#222222"
BORDER = "#2a2a2a"
TEXT   = "#f0f0f0"
MUTED  = "#666666"
ACCENT = "#6366f1"
GREEN  = "#22c55e"
WARN   = "#f59e0b"
DANGER = "#ef4444"

def fmt(v):
    try: return f"€ {float(v):,.2f}"
    except: return "€ 0,00"

def status_color(s):
    return {"emitida":WARN,"confirmada":"#38bdf8","retorno":ACCENT,"fechada":GREEN}.get(s,MUTED)

# ── Reusable widgets ──────────────────────────────────────────────────────────
def btn(parent, text, cmd, color=ACCENT, width=120, height=36, **kw):
    return ctk.CTkButton(parent, text=text, command=cmd, fg_color=color,
                         hover_color=_darken(color), width=width, height=height,
                         corner_radius=8, font=ctk.CTkFont(size=12, weight="bold"), **kw)

def entry(parent, placeholder="", width=200, **kw):
    return ctk.CTkEntry(parent, placeholder_text=placeholder, width=width,
                        fg_color=SURF2, border_color=BORDER, text_color=TEXT,
                        corner_radius=8, **kw)

def _darken(hex_color):
    try:
        h = hex_color.lstrip("#")
        r,g,b = int(h[0:2],16), int(h[2:4],16), int(h[4:6],16)
        return f"#{max(0,r-30):02x}{max(0,g-30):02x}{max(0,b-30):02x}"
    except: return hex_color

def card(parent, **kw):
    return ctk.CTkFrame(parent, fg_color=SURF, corner_radius=12,
                        border_color=BORDER, border_width=1, **kw)

# ── Simple Treeview replacement using CTkScrollableFrame + rows ───────────────
class FlatTable(ctk.CTkScrollableFrame):
    """Tabela flat com cabeçalho fixo e linhas clicáveis."""
    def __init__(self, parent, columns, widths, height=400, **kw):
        super().__init__(parent, fg_color=SURF, corner_radius=12,
                         border_color=BORDER, border_width=1, height=height, **kw)
        self.columns = columns; self.widths = widths
        self._rows = []; self._selected = None; self._on_select = None
        self._sel_widgets = []
        self._build_header()

    def _build_header(self):
        hdr = ctk.CTkFrame(self, fg_color=SURF2, corner_radius=0, height=34)
        hdr.pack(fill="x", padx=0, pady=(0,1))
        hdr.pack_propagate(False)
        for i,(col,w) in enumerate(zip(self.columns, self.widths)):
            ctk.CTkLabel(hdr, text=col, width=w, font=ctk.CTkFont(size=11, weight="bold"),
                         text_color=MUTED, anchor="w").grid(row=0,column=i,padx=(8 if i==0 else 4,4),pady=6)

    def _truncate(self, text, width):
        """Corta o texto e mete '..' se for maior que a largura da coluna para não desalinhar"""
        text = str(text).replace('\n', ' ')
        # Calcula quantos caracteres cabem em média (assumindo ~8.5 pixels por letra)
        max_chars = max(3, int(width / 8.5))
        if len(text) > max_chars:
            return text[:max_chars-2] + ".."
        return text

    def set_rows(self, data):
        """data: list of tuples matching columns."""
        import gc  # Importa o limpa-memórias do Python
        
        for w in self._rows: 
            w.destroy()
        
        self._rows.clear()
        self._selected = None
        
        # --- CORREÇÃO DO IMPASSE (DEADLOCK) ---
        # Força o sistema a libertar a memória visual IMEDIATAMENTE aqui,
        # impedindo que as threads secundárias tentem fazê-lo e bloqueiem o Mac.
        gc.collect()
        
        # --- LIMITE INTELIGENTE ---
        MAX = 100
        mostrar_dados = data[:MAX]
        
        for idx, row in enumerate(mostrar_dados):
            bg = SURF if idx%2==0 else SURF2
            f = ctk.CTkFrame(self, fg_color=bg, corner_radius=0, height=32)
            f.pack(fill="x")
            f.pack_propagate(False)
            for i,(val,w) in enumerate(zip(row, self.widths)):
                val_str = self._truncate(val, w)
                lbl = ctk.CTkLabel(f, text=val_str, width=w, font=ctk.CTkFont(size=11),
                                   text_color=TEXT, anchor="w")
                lbl.grid(row=0, column=i, padx=(8 if i==0 else 4,4), pady=4)
                lbl.bind("<Button-1>", lambda e,fi=f,ri=idx: self._click(fi,ri))
            f.bind("<Button-1>", lambda e,fi=f,ri=idx: self._click(fi,ri))
            self._rows.append(f)
            
        if len(data) > MAX:
            f_aviso = ctk.CTkFrame(self, fg_color=SURF2, corner_radius=0, height=32)
            f_aviso.pack(fill="x")
            f_aviso.pack_propagate(False)
            ctk.CTkLabel(f_aviso, text=f"... e mais {len(data)-MAX} ocultos. Use a pesquisa.", 
                         font=ctk.CTkFont(size=11, slant="italic"), text_color=MUTED).pack(pady=6)
            self._rows.append(f_aviso)

    def _click(self, frame, row_idx):
        for f in self._rows:
            f.configure(fg_color=SURF if self._rows.index(f)%2==0 else SURF2)
        frame.configure(fg_color="#1e1e3a")
        self._selected = row_idx
        if self._on_select: self._on_select(row_idx)

    def get_selected_row(self):
        if self._selected is None: return None
        return self._selected

    def bind_select(self, fn): self._on_select = fn
    def bind_double(self, fn):
        for f in self._rows:
            f.bind("<Double-1>", lambda e,fi=f: fn())


# ══════════════════════════════════════════════════════════════════════════════
# Main App
# ══════════════════════════════════════════════════════════════════════════════
class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Gestão de Revendedoras")
        self.geometry("1300x800"); self.minsize(1000,640)
        self.configure(fg_color=BG)
        self.public_url = None
        self._build_ui()
        self.after(200, self._start_services)
        self.report_callback_exception = self._gui_exception_handler

    def _gui_exception_handler(self, exc, val, tb):
        texto_erro = "".join(traceback.format_exception(exc, val, tb))
        logging.error(f"Erro de Interface (Ação do Utilizador):\n{texto_erro}\n" + "-"*50)
        messagebox.showerror("Erro Interno", f"Ocorreu um erro na aplicação.\nOs detalhes foram guardados no ficheiro:\n{LOG_FILE}")

    def _start_services(self):
        threading.Thread(target=run_server, args=(PORT,), daemon=True).start()
        local_ip = get_local_ip()
        self.public_url = f"http://{local_ip}:{PORT}"
        self.after(0, lambda: self.lbl_url.configure(text=self.public_url, text_color=GREEN))

    def _build_ui(self):
        self.protocol("WM_DELETE_WINDOW", self._quit)

        # ── Sidebar ──────────────────────────────────────────────────────────
        self.sidebar = ctk.CTkFrame(self, width=200, fg_color=SURF, corner_radius=0)
        self.sidebar.pack(side="left", fill="y"); self.sidebar.pack_propagate(False)

        ctk.CTkLabel(self.sidebar, text="📦", font=ctk.CTkFont(size=28)).pack(pady=(28,0))
        ctk.CTkLabel(self.sidebar, text="ANORI", font=ctk.CTkFont(size=13,weight="bold"),
                     text_color=TEXT).pack()
        ctk.CTkLabel(self.sidebar, text="Gestão", font=ctk.CTkFont(size=10),
                     text_color=MUTED).pack(pady=(0,20))
        ctk.CTkFrame(self.sidebar, height=1, fg_color=BORDER).pack(fill="x",padx=16,pady=(0,12))

        self._nav_btns = {}
        nav = [("🏠  Dashboard","dashboard"),("📋  Notas","notas"),
               ("👩  Revendedoras","revendedoras"),("📦  Produtos","produtos"),
               ("🧰  Kits", "kits"), ("💸  Caixa", "caixa"), ("📊  Relatórios","relatorios")]
        for label_text, key in nav:
            b = ctk.CTkButton(self.sidebar, text=label_text, width=172, height=36,
                              fg_color="transparent", hover_color=SURF2,
                              text_color=MUTED, anchor="w",
                              font=ctk.CTkFont(size=12),
                              command=lambda k=key: self.show_page(k))
            b.pack(padx=14, pady=2); self._nav_btns[key] = b

        ctk.CTkFrame(self.sidebar, height=1, fg_color=BORDER).pack(fill="x",padx=16,pady=12)
        ctk.CTkLabel(self.sidebar, text="📶 URL na rede local:", font=ctk.CTkFont(size=9),
                     text_color=MUTED).pack(padx=14,anchor="w")
        self.lbl_url = ctk.CTkLabel(self.sidebar, text="A iniciar servidor…",
                                     font=ctk.CTkFont(size=8), text_color=WARN,
                                     wraplength=180, justify="left")
        self.lbl_url.pack(padx=14,anchor="w",pady=(2,0))

        # ── Content ───────────────────────────────────────────────────────────
        self.content = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        self.content.pack(side="left", fill="both", expand=True)

        self.pages = {
            "dashboard":    DashboardPage(self.content, self),
            "notas":        NotasPage(self.content, self),
            "revendedoras": RevendedorasPage(self.content, self),
            "produtos":     ProdutosPage(self.content, self),
            "kits":         KitsPage(self.content, self),
            "caixa":        CaixaPage(self.content, self),
            "relatorios":   RelatoriosPage(self.content, self),
        }
        self.show_page("dashboard")

    def show_page(self, key):
        for p in self.pages.values(): p.pack_forget()
        self.pages[key].pack(fill="both", expand=True)
        self.pages[key].refresh()
        for k,b in self._nav_btns.items():
            b.configure(fg_color=ACCENT if k==key else "transparent",
                        text_color=TEXT if k==key else MUTED)

    def _quit(self):
        self.destroy()

    def load_async(self, fn, on_done, on_error=None):
        def _run():
            try:
                data = fn()
                self.after(0, lambda: on_done(data))
            except Exception as e:
                if on_error: self.after(0, lambda: on_error(str(e)))
        threading.Thread(target=_run, daemon=True).start()


# ── Base Page ─────────────────────────────────────────────────────────────────
class BasePage(ctk.CTkFrame):
    def __init__(self, parent, app):
        super().__init__(parent, fg_color=BG, corner_radius=0)
        self.app = app; self._built = False

    def refresh(self):
        if not self._built: self._build(); self._built=True
        self._load()

    def _build(self): pass
    def _load(self): pass

    def page_header(self, title, btn_text=None, btn_cmd=None):
        f = ctk.CTkFrame(self, fg_color="transparent")
        f.pack(fill="x", padx=24, pady=(20,8))
        ctk.CTkLabel(f, text=title, font=ctk.CTkFont(size=20,weight="bold"),
                     text_color=TEXT).pack(side="left")
        if btn_text:
            btn(f, btn_text, btn_cmd, color=GREEN, width=140).pack(side="right")

    def search_bar(self, parent, on_change, placeholder="Pesquisar…"):
        f = ctk.CTkFrame(parent, fg_color="transparent")
        f.pack(fill="x", padx=24, pady=(0,10))
        sv = ctk.StringVar()
        def _debounce(*_):
            if hasattr(self,"_sa"): self.after_cancel(self._sa)
            self._sa = self.after(300, lambda: on_change(sv.get().strip()))
        sv.trace_add("write", _debounce)
        e = ctk.CTkEntry(f, textvariable=sv, placeholder_text=f"🔍  {placeholder}",
                         width=300, height=34, fg_color=SURF2, border_color=BORDER,
                         text_color=TEXT, corner_radius=8)
        e.pack(side="left")
        return f, sv

    def action_bar(self, parent, actions):
        """actions: list of (text, cmd, color)"""
        f = ctk.CTkFrame(parent, fg_color="transparent")
        f.pack(fill="x", padx=24, pady=(0,8))
        for text, cmd, color in actions:
            btn(f, text, cmd, color=color, width=130).pack(side="left", padx=(0,8))
        return f

    def load_async(self, fn, on_done, on_error=None):
        self.app.load_async(fn, on_done, on_error)


# ══════════════════════════════════════════════════════════════════════════════
# Dashboard
# ══════════════════════════════════════════════════════════════════════════════
class DashboardPage(BasePage):
    def _build(self):
        self.page_header("Dashboard")
        # KPI row
        kf = ctk.CTkFrame(self, fg_color="transparent")
        kf.pack(fill="x", padx=24, pady=(0,16))
        self._kpis = []
        for i,(l,ic,color) in enumerate([("Revendedoras","👩",ACCENT),("Produtos","📦",GREEN),
                                         ("Notas Abertas","📋",WARN),("Faturado","💰","#a855f7")]):
            c = card(kf)
            c.grid(row=0,column=i,padx=(0,12),sticky="nsew"); kf.columnconfigure(i,weight=1)
            ctk.CTkLabel(c,text=ic,font=ctk.CTkFont(size=26)).pack(pady=(16,4),padx=16,anchor="w")
            lv=ctk.CTkLabel(c,text="—",font=ctk.CTkFont(size=22,weight="bold"),text_color=color)
            lv.pack(padx=16,anchor="w")
            ctk.CTkLabel(c,text=l,font=ctk.CTkFont(size=11),text_color=MUTED).pack(padx=16,anchor="w",pady=(0,16))
            self._kpis.append(lv)
        # Charts
        cf = ctk.CTkFrame(self,fg_color="transparent")
        cf.pack(fill="both",expand=True,padx=24,pady=(0,16))
        cf.columnconfigure(0,weight=1); cf.columnconfigure(1,weight=1)
        self._charts=[]
        for col in range(2):
            c = card(cf); c.grid(row=0,column=col,padx=(0,12 if col==0 else 0),sticky="nsew")
            fig=Figure(figsize=(4,2.5),facecolor="#1a1a1a")
            ax=fig.add_subplot(111,facecolor="#111")
            canvas=FigureCanvasTkAgg(fig,master=c); canvas.draw()
            canvas.get_tk_widget().pack(fill="both",expand=True,padx=8,pady=8)
            self._charts.append((fig,ax,canvas))
        # Recent notas
        ctk.CTkLabel(self,text="Notas Recentes",font=ctk.CTkFont(size=13,weight="bold"),
                     text_color=TEXT).pack(padx=24,anchor="w",pady=(0,6))
        cols=("Número","Revendedora","Status","Emitida","T.Enviado","T.Vendido","Comissão","T.Líquido")
        widths=[130,180,100,140,110,110,110,110]
        self._rec = FlatTable(self,cols,widths,height=160)
        self._rec.pack(fill="x",padx=24,pady=(0,16))

    def _load(self):
        def _get():
            db=get_db()
            st={
                "rev":  db.execute("SELECT COUNT(*) FROM revendedoras WHERE ativa=1").fetchone()[0],
                "prod": db.execute("SELECT COUNT(*) FROM produtos WHERE ativo=1").fetchone()[0],
                "ab":   db.execute("SELECT COUNT(*) FROM notas WHERE status NOT IN ('fechada')").fetchone()[0],
                "vend": db.execute("SELECT COALESCE(SUM(total_vendido),0) FROM notas WHERE status='fechada'").fetchone()[0],
                "com":  db.execute("SELECT COALESCE(SUM(valor_comissao),0) FROM notas WHERE status='fechada'").fetchone()[0],
                "liq":  db.execute("SELECT COALESCE(SUM(valor_receber),0) FROM notas WHERE status='fechada'").fetchone()[0],
            }
            tr=db.execute("""SELECT r.nome,COALESCE(SUM(n.total_vendido),0) as v FROM revendedoras r
                LEFT JOIN notas n ON n.revendedora_id=r.id AND n.status='fechada'
                WHERE r.ativa=1 GROUP BY r.id ORDER BY v DESC LIMIT 5""").fetchall()
            tp=db.execute("""SELECT p.nome,COALESCE(SUM(ni.qtd_vendida),0) as q FROM produtos p
                LEFT JOIN nota_itens ni ON ni.produto_id=p.id
                LEFT JOIN notas n ON n.id=ni.nota_id AND n.status='fechada'
                WHERE p.ativo=1 GROUP BY p.id ORDER BY q DESC LIMIT 5""").fetchall()
            rec=db.execute("""SELECT n.*,r.nome as rn FROM notas n
                JOIN revendedoras r ON r.id=n.revendedora_id
                ORDER BY n.data_emissao DESC LIMIT 6""").fetchall()
            db.close()
            return st,tr,tp,[dict(r) for r in rec]
        self.load_async(_get, self._update)

    def _update(self, data):
        st,tr,tp,rec=data
        vals=[str(st["rev"]), str(st["prod"]), str(st["ab"]), fmt(st["liq"])]
        for lv,v in zip(self._kpis,vals): lv.configure(text=v)
        self._kpis[2].master.winfo_children()[2].configure(text="Notas Abertas")
        self._kpis[3].master.winfo_children()[2].configure(text=f"Total Líquido (Comissão: {fmt(st['com'])})")
        charts=[("Top Revendedoras",[r["nome"] for r in tr],[r["v"] for r in tr],ACCENT),
                ("Mais Vendidos (un.)",[p["nome"] for p in tp],[p["q"] for p in tp],GREEN)]
        for idx,(title,labels,values,color) in enumerate(charts):
            fig,ax,canvas=self._charts[idx]; ax.clear(); ax.set_facecolor("#111")
            if labels:
                short=[l[:16]+"…" if len(l)>16 else l for l in labels]
                ax.barh(short,values,color=color,height=0.5)
                mx=max(values) if values else 1
                for i,v in enumerate(values): ax.text(mx*.02+v,i,f"{v:.0f}",va="center",fontsize=7,color=TEXT)
            ax.set_title(title,color=TEXT,fontsize=8,pad=4)
            ax.tick_params(colors=MUTED,labelsize=7)
            for sp in ax.spines.values(): sp.set_color(BORDER)
            fig.tight_layout(pad=.8); canvas.draw_idle()
        rows = []
        for n in rec:
            def f_dt(d): 
                return f"{d[8:10]}/{d[5:7]}" if d else "—"

            rows.append((
                n["numero"],
                n["rn"],
                n["status"].upper(),
                f_dt(n.get("data_emissao")),
                fmt(n.get("total_enviado", 0)),
                fmt(n.get("total_vendido", 0)),
                fmt(n.get("valor_comissao", 0)),
                fmt(n.get("valor_receber", 0))
            ))
        self._rec.set_rows(rows)

# ══════════════════════════════════════════════════════════════════════════════
# Revendedoras
# ══════════════════════════════════════════════════════════════════════════════
class RevendedorasPage(BasePage):
    def _build(self):
        self.page_header("Revendedoras","+ Nova",lambda: RevDialog(self,self.app).show())
        sf, self._sv = self.search_bar(self, self._search)
        self.action_bar(self,[("✏ Editar",self._edit,ACCENT),("⏻ Toggle",self._toggle,DANGER)])
        cols=("ID","Nome","Telefone","Endereço","Notas","Faturado","Estado")
        widths=[45,190,120,190,60,110,80]
        self._table = FlatTable(self,cols,widths)
        self._table.pack(fill="both",expand=True,padx=24,pady=(0,16))
        self._all_rows=[]

    def _load(self):
        def _get():
            db=get_db()
            rows=db.execute("""SELECT r.*,COUNT(n.id) as qn,
                COALESCE(SUM(CASE WHEN n.status='fechada' THEN n.total_vendido ELSE 0 END),0) as fat
                FROM revendedoras r LEFT JOIN notas n ON n.revendedora_id=r.id
                GROUP BY r.id ORDER BY r.nome""").fetchall()
            db.close(); return [dict(r) for r in rows]
        self.load_async(_get, self._populate)

    def _populate(self, rows):
        self._all_rows = rows
        self._apply(rows)

    def _apply(self, rows):
        self._current_rows = rows
        
        data=[(r["id"],r["nome"],r.get("telefone","") or "—",r.get("endereco","") or "—",
               r["qn"],fmt(r["fat"]),"Ativa" if r["ativa"] else "Inativa") for r in rows]
        self._table.set_rows(data)

    def _search(self, q):
        if not q: self._apply(self._all_rows); return
        q=q.lower()
        self._apply([r for r in self._all_rows
                     if q in r["nome"].lower() or q in (r.get("telefone","") or "").lower()
                     or q in (r.get("endereco","") or "").lower()])

    def _sel(self):
        i=self._table.get_selected_row()
        if i is None: messagebox.showwarning("","Selecione uma revendedora."); return None
        return self._current_rows[i]

    def _edit(self):
        r=self._sel()
        if r: RevDialog(self,self.app,r).show()

    def _toggle(self):
        r=self._sel()
        if r and messagebox.askyesno("Confirmar","Alterar estado?"):
            db=get_db()
            db.execute("UPDATE revendedoras SET ativa=1-ativa WHERE id=?",(r["id"],))
            db.commit(); db.close(); self._load()


class RevDialog(ctk.CTkToplevel):
    def __init__(self,parent,app,data=None):
        super().__init__(parent); self.app=app; self.data=data
        self.title("Nova Revendedora" if not data else "Editar Revendedora")
        self.geometry("420x420"); self.resizable(False,False)
        self.configure(fg_color=SURF); self._build(); self.grab_set()

    def show(self): self.wait_window()

    def _build(self):
        ctk.CTkLabel(self,text="Nova Revendedora" if not self.data else "Editar Revendedora",
                     font=ctk.CTkFont(size=15,weight="bold"),text_color=TEXT).pack(padx=20,pady=(18,14),anchor="w")
        for lbl,attr,ph in [("Nome *","e_nome","Nome da revendedora"),
                             ("Telefone","e_tel","9xx xxx xxx"),
                             ("Endereço","e_end","Rua, nº, cidade")]:
            ctk.CTkLabel(self,text=lbl,font=ctk.CTkFont(size=11),text_color=MUTED).pack(padx=20,anchor="w")
            e=entry(self,placeholder=ph,width=380)
            e.pack(padx=20,pady=(2,8))
            if self.data: e.insert(0,self.data.get(attr.replace("e_","").replace("nome","nome").replace("tel","telefone").replace("end","endereco"),"") or "")
            setattr(self,attr,e)
        if self.data:
            self.e_nome.delete(0,"end"); self.e_nome.insert(0,self.data.get("nome",""))
            self.e_tel.delete(0,"end");  self.e_tel.insert(0,self.data.get("telefone","") or "")
            self.e_end.delete(0,"end");  self.e_end.insert(0,self.data.get("endereco","") or "")
        btn(self,"💾 Salvar",self._save,color=GREEN,width=380,height=40).pack(padx=20,pady=12)

    def _save(self):
        nome = self.e_nome.get().strip()
        tel  = self.e_tel.get().strip()
        end  = self.e_end.get().strip()

        if not nome: 
            messagebox.showerror("Erro", "O nome da revendedora é obrigatório.")
            return
        
        db = get_db()
        if self.data:
            db.execute("UPDATE revendedoras SET nome=?, telefone=?, endereco=? WHERE id=?",
                       (nome, tel, end, self.data["id"]))
        else:
            db.execute("INSERT INTO revendedoras (nome, telefone, endereco) VALUES (?,?,?)",
                       (nome, tel, end))
        db.commit()
        db.close()
        self.app.pages["revendedoras"]._load()
        self.destroy()


# ══════════════════════════════════════════════════════════════════════════════
# Produtos
# ══════════════════════════════════════════════════════════════════════════════
class ProdutosPage(BasePage):
    def _build(self):
        self.page_header("Produtos & Estoque","+ Novo",lambda: ProdDialog(self,self.app).show())
        self.search_bar(self,self._search,"Pesquisar por nome ou descrição…")
        self.action_bar(self,[("✏ Editar",self._edit,ACCENT),("+ Stock",self._entrada,WARN),("Apagar",self._apagar,DANGER)])
        cols=("ID","Nome","Descrição","P.Custo","P.Venda","Stock","Estado")
        widths=[45,200,180,95,95,70,75]
        self._table=FlatTable(self,cols,widths)
        self._table.pack(fill="both",expand=True,padx=24,pady=(0,16))
        self._all_rows=[]

    def _load(self):
        def _get():
            db=get_db(); rows=db.execute("SELECT * FROM produtos ORDER BY nome").fetchall()
            db.close(); return [dict(r) for r in rows]
        self.load_async(_get,self._populate)

    def _populate(self,rows):
        self._all_rows=rows; self._apply(rows)

    def _apply(self,rows):
        if not hasattr(self, "_table"):
            return
        self._current_rows = rows
        
        data=[(r["id"],r["nome"],r.get("descricao","") or "—",
               fmt(r["preco_custo"]),fmt(r["preco_venda"]),r["stock"],
               "Ativo" if r["ativo"] else "Inativo") for r in rows]
        self._table.set_rows(data)

    def _search(self,q):
        if not q: self._apply(self._all_rows); return
        q=q.lower()
        self._apply([r for r in self._all_rows
                     if q in r["nome"].lower() or q in (r.get("descricao","") or "").lower()])

    def _sel(self):
        i=self._table.get_selected_row()
        if i is None: messagebox.showwarning("","Selecione um produto."); return None
        return self._current_rows[i]

    def _edit(self):
        p=self._sel()
        if p: ProdDialog(self,self.app,p).show()

    def _entrada(self):
        p = self._sel()
        if p:
            dialog = StockInputDialog(
                self.app, 
                title="Entrada de Stock",
                text=f"Quantidade a adicionar para:\n{p['nome']}"
            )
            
            dialog.geometry(f"+{self.app.winfo_x() + 500}+{self.app.winfo_y() + 300}")
            
            res = dialog.get_input()
            
            if res:
                try:
                    q = int(res)
                    if q > 0:
                        db = get_db()
                        db.execute("UPDATE produtos SET stock=stock+? WHERE id=?", (q, p["id"]))
                        db.commit()
                        db.close()
                        self._load()
                    else:
                        messagebox.showwarning("Aviso", "A quantidade deve ser maior que zero.")
                except ValueError:
                    messagebox.showerror("Erro", "Por favor, insira um número inteiro válido.")

    def _apagar(self):
        p = self._sel()
        if p:
            if messagebox.askyesno("Confirmar Exclusão", f"Tem a certeza que deseja apagar '{p['nome']}'?"):
                db = get_db()
                try:
                    usado = db.execute("SELECT COUNT(*) FROM nota_itens WHERE produto_id=?", (p["id"],)).fetchone()[0]
                    
                    if usado > 0:
                        db.execute("UPDATE produtos SET ativo=0 WHERE id=?", (p["id"],))
                        messagebox.showinfo("Informação", "Este produto já tem histórico de envios/vendas.\nPara não corromper os relatórios antigos, ele foi marcado como 'Inativo' e já não aparecerá em novas notas.")
                    else:
                        db.execute("DELETE FROM produtos WHERE id=?", (p["id"],))
                        
                    db.commit()
                except Exception as e:
                    messagebox.showerror("Erro", f"Não foi possível apagar o produto:\n{e}")
                finally:
                    db.close()
                
                self._load()


class ProdDialog(ctk.CTkToplevel):
    def __init__(self,parent,app,data=None):
        super().__init__(parent); self.app=app; self.data=data
        self.title("Novo Produto" if not data else "Editar Produto")
        self.geometry("420x520"); self.resizable(False,False)
        self.configure(fg_color=SURF); self._build(); self.grab_set()

    def show(self): self.wait_window()

    def _build(self):
        ctk.CTkLabel(self,text="Novo Produto" if not self.data else "Editar Produto",
                     font=ctk.CTkFont(size=15,weight="bold"),text_color=TEXT).pack(padx=20,pady=(18,14),anchor="w")
        fields=[("Nome *","e_nome","Nome do produto"),("Descrição","e_desc","Opcional"),
                ("Preço Custo (€)","e_custo","0.00"),("Preço Venda (€)","e_venda","0.00"),
                ("Stock inicial","e_stock","0")]
        for lbl,attr,ph in fields:
            ctk.CTkLabel(self,text=lbl,font=ctk.CTkFont(size=11),text_color=MUTED).pack(padx=20,anchor="w")
            e=entry(self,placeholder=ph,width=380); e.pack(padx=20,pady=(2,6))
            setattr(self,attr,e)
        if self.data:
            self.e_nome.insert(0,self.data.get("nome",""))
            self.e_desc.insert(0,self.data.get("descricao","") or "")
            self.e_custo.insert(0,str(self.data.get("preco_custo",0)))
            self.e_venda.insert(0,str(self.data.get("preco_venda",0)))
            self.e_stock.insert(0,str(self.data.get("stock",0)))
        else:
            self.e_custo.insert(0,"0"); self.e_venda.insert(0,"0"); self.e_stock.insert(0,"0")
        btn(self,"💾 Salvar",self._save,color=GREEN,width=380,height=40).pack(padx=20,pady=12)

    def _save(self):
        nome = self.e_nome.get().strip()
        desc = self.e_desc.get().strip()
        if not nome: 
            messagebox.showerror("Erro", "O nome do produto é obrigatório.")
            return

        try: 
            custo = float(self.e_custo.get().replace(',', '.') or 0)
            venda = float(self.e_venda.get().replace(',', '.') or 0)
            stock = int(self.e_stock.get() or 0)
        except ValueError: 
            messagebox.showerror("Erro", "Valores numéricos inválidos (use pontos para decimais).")
            return

        db = get_db()
        if self.data:
            db.execute("UPDATE produtos SET nome=?, descricao=?, preco_custo=?, preco_venda=?, stock=? WHERE id=?",
                       (nome, desc, custo, venda, stock, self.data["id"]))
        else:
            db.execute("INSERT INTO produtos (nome, descricao, preco_custo, preco_venda, stock) VALUES (?,?,?,?,?)",
                       (nome, desc, custo, venda, stock))
        db.commit()
        db.close()
        self.app.pages["produtos"]._load()
        self.destroy()

# ══════════════════════════════════════════════════════════════════════════════
# Kits de Produtos
# ══════════════════════════════════════════════════════════════════════════════
# ══════════════════════════════════════════════════════════════════════════════
# Kits de Produtos
# ══════════════════════════════════════════════════════════════════════════════
class KitsPage(BasePage):
    def _build(self):
        self.page_header("Kits Predefinidos", "+ Novo Kit", lambda: KitDialog(self, self.app).show())
        
        # --- NOVOS BOTÕES NA ACTION BAR ---
        self.action_bar(self, [
            ("✏️ Editar", self._edit, ACCENT),
            ("📋 Duplicar", self._duplicar, "#8b5cf6"),
            ("🗑️ Apagar Kit", self._apagar, DANGER)
        ])
        
        cols = ("ID do Sistema", "Número/Nome do Kit", "Total de Artigos Diferentes", "Total de Peças")
        widths = [100, 200, 200, 150]
        self._table = FlatTable(self, cols, widths)
        self._table.pack(fill="both", expand=True, padx=24, pady=(0, 16))
        self._all_rows = []

    def _load(self):
        def _get():
            db = get_db()
            rows = db.execute("""
                SELECT k.id, k.numero, COUNT(ki.id) as qtd_artigos, COALESCE(SUM(ki.qtd), 0) as total_pecas
                FROM kits k
                LEFT JOIN kit_itens ki ON ki.kit_id = k.id
                WHERE k.ativo = 1
                GROUP BY k.id
                ORDER BY k.numero COLLATE NOCASE ASC
            """).fetchall()
            db.close()
            return [dict(r) for r in rows]
        self.load_async(_get, self._populate)

    def _populate(self, rows):
        self._all_rows = rows
        data = [(r["id"], r["numero"], r["qtd_artigos"], r["total_pecas"]) for r in rows]
        self._table.set_rows(data)

    def _sel(self):
        i = self._table.get_selected_row()
        if i is None: 
            messagebox.showwarning("", "Selecione um Kit.")
            return None
        return self._all_rows[i]

    def _edit(self):
        kit = self._sel()
        if kit:
            KitDialog(self, self.app, data=kit, duplicate=False).show()

    def _duplicar(self):
        kit = self._sel()
        if kit:
            KitDialog(self, self.app, data=kit, duplicate=True).show()

    def _apagar(self):
        kit = self._sel()
        if not kit: return
        
        if messagebox.askyesno("Confirmar", f"Tem a certeza que deseja apagar o Kit '{kit['numero']}' (ID: {kit['id']})?"):
            db = get_db()
            db.execute("UPDATE kits SET ativo=0 WHERE id=?", (kit["id"],))
            db.commit()
            db.close()
            self._load()

class KitDialog(ctk.CTkToplevel):
    def __init__(self, parent, app, data=None, duplicate=False):
        super().__init__(parent)
        self.app = app
        self.data = data
        self.duplicate = duplicate
        self.itens = []  
        
        titulo = "Novo Kit"
        if self.data:
            titulo = "Duplicar Kit" if self.duplicate else "Editar Kit"
            
        self.title(titulo)
        self.geometry("600x600")
        self.resizable(False, False)
        self.configure(fg_color=SURF)
        self._prods = []
        self._build()
        self.grab_set()
        self._load_data()

    def show(self): 
        self.wait_window()

    def _load_data(self):
        def _get():
            db = get_db()
            prods = db.execute("SELECT * FROM produtos WHERE ativo=1 ORDER BY nome COLLATE NOCASE ASC").fetchall()
            kit_items = []
            
            if self.data:
                kit_items = db.execute('''
                    SELECT ki.produto_id as id, p.nome, ki.qtd
                    FROM kit_itens ki
                    JOIN produtos p ON p.id = ki.produto_id
                    WHERE ki.kit_id = ?
                ''', (self.data["id"],)).fetchall()
            db.close()
            return [dict(p) for p in prods], [dict(k) for k in kit_items]
            
        def _done(result):
            prods, kit_items = result
            self._prods = prods
            self.prod_cb.configure(values=[p['nome'] for p in prods])
            self.prod_cb.set("")
            
            if self.data:
                self.itens = kit_items
                self._refresh()
                
                self.e_num.delete(0, "end")
                if self.duplicate:
                    self.e_num.insert(0, f"{self.data['numero']} - Cópia")
                else:
                    self.e_num.insert(0, self.data['numero'])
                    
        self.app.load_async(_get, _done)

    def _build(self):
        titulo = "Criar Novo Kit"
        if self.data:
            titulo = "Duplicar Kit" if self.duplicate else "Editar Kit"
            
        ctk.CTkLabel(self, text=titulo, font=ctk.CTkFont(size=15, weight="bold"), text_color=TEXT).pack(padx=20, pady=(18, 14), anchor="w")
        
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=20, pady=(0, 8))
        ctk.CTkLabel(top, text="Identificação / Número do Kit *", font=ctk.CTkFont(size=11), text_color=MUTED).pack(anchor="w")
        self.e_num = entry(top, placeholder="Ex: 4", width=380)
        self.e_num.pack(anchor="w", pady=4)
        
        ctk.CTkFrame(self, height=1, fg_color=BORDER).pack(fill="x", padx=20, pady=8)
        
        ctk.CTkLabel(self, text="Produtos do Kit", font=ctk.CTkFont(size=12, weight="bold"), text_color=TEXT).pack(padx=20, anchor="w")
        mid = ctk.CTkFrame(self, fg_color="transparent")
        mid.pack(fill="x", padx=20, pady=8)
        self.prod_cb = ctk.CTkComboBox(mid, values=[], width=300, fg_color=SURF2, border_color=BORDER, text_color=TEXT)
        self.prod_cb.grid(row=0, column=0, padx=(0, 8))
        self.prod_cb.bind("<KeyRelease>", self._filter_prods)
        ctk.CTkLabel(mid, text="Qtd:", font=ctk.CTkFont(size=11), text_color=MUTED).grid(row=0, column=1)
        self.e_qtd = entry(mid, placeholder="1", width=50)
        self.e_qtd.insert(0, "1")
        self.e_qtd.grid(row=0, column=2, padx=8)
        btn(mid, "+ Add", self._add, color=GREEN, width=70, height=32).grid(row=0, column=3)
        
        self._tbl = FlatTable(self, ("Produto", "Qtd"), [380, 100], height=200)
        self._tbl.pack(fill="x", padx=20, pady=(0, 4))
        
        bot = ctk.CTkFrame(self, fg_color="transparent")
        bot.pack(fill="x", padx=20, pady=8)
        
        btn(bot, "✕ Remover", self._rem, color=DANGER, width=100, height=32).pack(side="left")
        
        # --- ADICIONADO: Botão para editar a quantidade ---
        btn(bot, "✏️ Editar Qtd", self._edit_qtd, color=WARN, width=110, height=32).pack(side="left", padx=(10, 0))
        
        btn(self, "💾 Salvar Kit", self._save, color=ACCENT, width=560, height=42).pack(padx=20, pady=8)

    def _add(self):
        nome = self.prod_cb.get()
        p = next((x for x in self._prods if x["nome"] == nome), None)
        if not p:
            messagebox.showerror("", "Selecione um produto da lista.")
            return
        try: qtd = int(self.e_qtd.get())
        except: return
        
        for it in self.itens:
            if it["id"] == p["id"]:
                it["qtd"] += qtd; self._refresh(); return
        self.itens.append({"id": p["id"], "nome": p["nome"], "qtd": qtd})
        self._refresh()
        self.prod_cb.set(""); self.e_qtd.delete(0, "end"); self.e_qtd.insert(0, "1")

    def _refresh(self):
        self._tbl.set_rows([(it["nome"], it["qtd"]) for it in self.itens])

    def _filter_prods(self, event):
        val = self.prod_cb.get().lower()
        all_prods = [p['nome'] for p in self._prods]
        if val == "":
            self.prod_cb.configure(values=all_prods)
        else:
            filtered = [p for p in all_prods if val in p.lower()]
            self.prod_cb.configure(values=filtered)

    def _rem(self):
        i = self._tbl.get_selected_row()
        if i is not None: 
            self.itens.pop(i)
            self._refresh()

    # --- ADICIONADO: Lógica para perguntar e alterar a quantidade ---
    def _edit_qtd(self):
        i = self._tbl.get_selected_row()
        if i is None: 
            messagebox.showwarning("", "Selecione primeiro um produto na lista abaixo para editar a quantidade.")
            return
            
        it = self.itens[i]
        dialog = ctk.CTkInputDialog(text=f"Nova quantidade para:\n{it['nome']}", title="Editar Quantidade")
        res = dialog.get_input()
        
        if res is not None:
            try:
                nova_qtd = int(res)
                if nova_qtd > 0:
                    self.itens[i]["qtd"] = nova_qtd
                    self._refresh()
                elif nova_qtd == 0:
                    # Se colocar 0, remove o produto automaticamente
                    self.itens.pop(i)
                    self._refresh()
                else:
                    messagebox.showwarning("Aviso", "A quantidade não pode ser negativa.")
            except ValueError:
                messagebox.showerror("Erro", "Por favor, insira um número inteiro válido.")

    def _save(self):
        num = self.e_num.get().strip()
        if not num:
            messagebox.showerror("", "O número/nome do Kit é obrigatório.")
            return
        if not self.itens:
            messagebox.showerror("", "O Kit tem de ter pelo menos 1 produto.")
            return
            
        db = get_db()
        cur = db.cursor()
        
        if self.data and not self.duplicate:
            kit_id = self.data["id"]
            cur.execute("UPDATE kits SET numero = ? WHERE id = ?", (num, kit_id))
            cur.execute("DELETE FROM kit_itens WHERE kit_id = ?", (kit_id,))
        else:
            cur.execute("INSERT INTO kits (numero) VALUES (?)", (num,))
            kit_id = cur.lastrowid
            
        for it in self.itens:
            cur.execute("INSERT INTO kit_itens (kit_id, produto_id, qtd) VALUES (?,?,?)", (kit_id, it["id"], it["qtd"]))
            
        db.commit()
        db.close()
        
        self.app.pages["kits"]._load()
        self.destroy()

# ══════════════════════════════════════════════════════════════════════════════
# Notas
# ══════════════════════════════════════════════════════════════════════════════
class NotasPage(BasePage):
    def _build(self):
        self.page_header("Notas","+ Emitir Nota",lambda: EmitirDialog(self,self.app).show())
        # Filter pills
        ff=ctk.CTkFrame(self,fg_color="transparent"); ff.pack(fill="x",padx=24,pady=(0,10))
        self._st_var=ctk.StringVar(value="todos")
        
        for s in ["todos", "emitida", "confirmada", "fechada"]:
            rb=ctk.CTkRadioButton(ff,text=s.capitalize(),variable=self._st_var,value=s,
                                   command=self._load,font=ctk.CTkFont(size=11),
                                   fg_color=ACCENT,border_color=BORDER)
            rb.pack(side="left",padx=(0,16))
            
        btn(ff,"🔄",self._load,color=SURF2,width=36,height=30).pack(side="right")
        cols=("Número","Revendedora","Status","Emitida","Fechamento","T.Enviado","T.Vendido","Comissão","T. Líquido")
        widths=[130,180,100,90,90,100,100,100,100]
        self._table=FlatTable(self,cols,widths)
        self._table.pack(fill="both",expand=True,padx=24,pady=(0,8))
        self._table.bind_select(lambda i: None)
        btn(self,"🔍 Ver / QR Code",self._ver,color=SURF2,width=160,height=34).pack(padx=24,anchor="w",pady=(0,16))
        self._all_notas=[]

    def _load(self):
        st=self._st_var.get() if hasattr(self,"_st_var") else "todos"
        def _get():
            db=get_db()
            q="SELECT n.*,r.nome as rn FROM notas n JOIN revendedoras r ON r.id=n.revendedora_id"
            if st!="todos": q+=f" WHERE n.status='{st}'"
            q+=" ORDER BY n.data_emissao DESC"
            rows=db.execute(q).fetchall(); db.close()
            return [dict(r) for r in rows]
        self.load_async(_get,self._populate)

    def _populate(self, rows):
        self._all_notas = rows
        data_rows = []
        for n in rows:
            def fmt_data(d):
                if not d: return "—"
                try:
                    return f"{d[8:10]}/{d[5:7]}"
                except: return "—"

            data_rows.append((
                n["numero"],
                n["rn"],
                n["status"].upper(),
                fmt_data(n.get("data_emissao")),
                fmt_data(n.get("data_fechamento")),
                fmt(n.get("total_enviado",0)),
                fmt(n.get("total_vendido", 0)),
                fmt(n.get("valor_comissao", 0)),
                fmt(n.get("valor_receber", 0))
            ))
        self._table.set_rows(data_rows)

    def _ver(self):
        i=self._table.get_selected_row()
        if i is None: messagebox.showwarning("","Selecione uma nota."); return
        VerNotaDialog(self,self.app,self._all_notas[i]["id"]).show()


class EmitirDialog(ctk.CTkToplevel):
    def __init__(self, parent, app, itens_duplicar=None, nota_edit=None):
        super().__init__(parent)
        self.app = app
        self.itens = []
        self.itens_duplicar = itens_duplicar or []
        self.nota_edit = nota_edit  # NOVO: Guarda os dados da nota se estivermos a editar
        
        self.title("Editar Nota" if nota_edit else "Emitir Nova Nota")
        self.geometry("740x680")
        self.configure(fg_color=SURF)
        self._revs = []
        self._prods = []
        self._kits = []
        self._build()
        self.grab_set()
        self._load_data()

    def show(self): 
        self.wait_window()

    def _load_data(self):
        def _get():
            db = get_db()
            revs = db.execute("SELECT * FROM revendedoras WHERE ativa=1 ORDER BY nome COLLATE NOCASE ASC").fetchall()
            
            # Vai buscar os produtos todos
            prods = db.execute("SELECT * FROM produtos WHERE ativo=1 ORDER BY nome COLLATE NOCASE ASC").fetchall()
            prods_list = [dict(p) for p in prods]
            
            # TRUQUE DE STOCK: Se estivermos a editar, repomos virtualmente o stock na memória
            # para o utilizador poder trabalhar com os valores corretos
            if self.nota_edit:
                old_itens = db.execute("SELECT produto_id, qtd_enviada FROM nota_itens WHERE nota_id=?", (self.nota_edit["id"],)).fetchall()
                for old in old_itens:
                    for p in prods_list:
                        if p["id"] == old["produto_id"]:
                            p["stock"] += old["qtd_enviada"]
                            break
                            
            # Filtramos para mostrar só os que têm stock > 0
            prods_final = [p for p in prods_list if p["stock"] > 0]
            
            kits_raw = db.execute("SELECT * FROM kits WHERE ativo=1 ORDER BY numero COLLATE NOCASE ASC").fetchall()
            kits = []
            for k in kits_raw:
                k_itens = db.execute("SELECT produto_id, qtd FROM kit_itens WHERE kit_id=?", (k["id"],)).fetchall()
                kits.append({"id": k["id"], "numero": k["numero"], "itens": [dict(i) for i in k_itens]})
            db.close()
            return [dict(r) for r in revs], prods_final, kits
            
        def _done(data):
            revs, prods, kits = data
            self._revs = revs
            self._prods = prods
            self._kits = kits
            
            self.rev_cb.configure(values=[r["nome"] for r in revs])
            self.rev_cb.set("")
            self.prod_cb.configure(values=[f"{p['nome']} (stock: {p['stock']})" for p in prods])
            self.prod_cb.set("")
            
            self.kit_cb.configure(values=[f"Kit {k['numero']} (ID: {k['id']})" for k in kits])
            self.kit_cb.set("")
            
            # Se for edição, preenchemos os dados da nota
            if self.nota_edit:
                self.rev_cb.set(self.nota_edit["rn"])
                self.e_obs.insert(0, self.nota_edit.get("observacoes", "") or "")
            
            if self.itens_duplicar:
                for it in self.itens_duplicar:
                    p = next((x for x in self._prods if x["id"] == it["produto_id"]), None)
                    if p:
                        qtd = it["qtd_enviada"]
                        if p["stock"] >= qtd:
                            self.itens.append({"id":p["id"], "nome":p["nome"], "qtd":qtd, "preco":p["preco_venda"], "stock":p["stock"]})
                        else:
                            messagebox.showwarning("Stock", f"O produto '{p['nome']}' tem apenas {p['stock']} em stock.")
                self._refresh()
                
        self.app.load_async(_get, _done)

    def _build(self):
        titulo = "Editar Nota Existente" if self.nota_edit else "Emitir Nova Nota"
        ctk.CTkLabel(self,text=titulo,font=ctk.CTkFont(size=15,weight="bold"),text_color=TEXT).pack(padx=20,pady=(18,8),anchor="w")
        
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=20, pady=(0, 4))
        top.columnconfigure(1, weight=1)
        ctk.CTkLabel(top, text="Revendedora *", font=ctk.CTkFont(size=11), text_color=MUTED).grid(row=0, column=0, sticky="w", pady=4)
        self.rev_cb = ctk.CTkComboBox(top, values=[], width=380, fg_color=SURF2, border_color=BORDER, text_color=TEXT)
        self.rev_cb.grid(row=0, column=1, padx=(8, 0), pady=4, sticky="w")
        self.rev_cb.bind("<KeyRelease>", self._filter_revs)
        
        ctk.CTkLabel(top, text="Observações", font=ctk.CTkFont(size=11), text_color=MUTED).grid(row=1, column=0, sticky="w", pady=4)
        self.e_obs = entry(top, placeholder="Opcional", width=380)
        self.e_obs.grid(row=1, column=1, padx=(8, 0), pady=4, sticky="w")
        
        ctk.CTkFrame(self, height=1, fg_color=BORDER).pack(fill="x", padx=20, pady=8)
        
        # Secção: Adicionar por KIT
        kt = ctk.CTkFrame(self, fg_color="transparent")
        kt.pack(fill="x", padx=20, pady=4)
        ctk.CTkLabel(kt, text="Importar KIT", font=ctk.CTkFont(size=12, weight="bold"), text_color="#8b5cf6").grid(row=0, column=0, sticky="w")
        self.kit_cb = ctk.CTkComboBox(kt, values=[], width=320, fg_color=SURF2, border_color=BORDER, text_color=TEXT)
        self.kit_cb.grid(row=0, column=1, padx=8)
        self.kit_cb.bind("<KeyRelease>", self._filter_kits)  
        btn(kt, "+ Inserir Kit", self._add_kit, color="#8b5cf6", width=120, height=32).grid(row=0, column=2)

        ctk.CTkFrame(self, height=1, fg_color=BORDER).pack(fill="x", padx=20, pady=8)

        # Secção: Adicionar Manualmente
        ctk.CTkLabel(self, text="Adicionar produto avulso", font=ctk.CTkFont(size=12, weight="bold"), text_color=TEXT).pack(padx=20, anchor="w")
        mid = ctk.CTkFrame(self, fg_color="transparent")
        mid.pack(fill="x", padx=20, pady=8)
        self.prod_cb = ctk.CTkComboBox(mid, values=[], width=360, fg_color=SURF2, border_color=BORDER, text_color=TEXT)
        self.prod_cb.grid(row=0, column=0, padx=(0,8))
        self.prod_cb.bind("<KeyRelease>", self._filter_prods)
        ctk.CTkLabel(mid, text="Qtd", font=ctk.CTkFont(size=11), text_color=MUTED).grid(row=0, column=1)
        self.e_qtd = entry(mid, placeholder="1", width=50)
        self.e_qtd.insert(0, "1")
        self.e_qtd.grid(row=0, column=2, padx=8)
        btn(mid, "+ Add", self._add, color=GREEN, width=80, height=32).grid(row=0, column=3)
        
        # Tabela
        cols = ("Produto", "Qtd", "Preço", "Subtotal")
        widths = [280, 60, 90, 90]
        self._tbl = FlatTable(self, cols, widths, height=160)
        self._tbl.pack(fill="x", padx=20, pady=(0, 4))
        
        bot = ctk.CTkFrame(self, fg_color="transparent")
        bot.pack(fill="x", padx=20, pady=8)
        btn(bot, "✕ Remover", self._rem, color=DANGER, width=120, height=32).pack(side="left")
        self.lbl_tot = ctk.CTkLabel(bot, text="Total: € 0,00", font=ctk.CTkFont(size=14, weight="bold"), text_color=GREEN)
        self.lbl_tot.pack(side="right")
        
        texto_botao = "💾 Salvar Alterações" if self.nota_edit else "✅ Emitir Nota"
        btn(self, texto_botao, self._emitir, color=ACCENT, width=700, height=42).pack(padx=20, pady=8)

    def _add_kit(self):
        val = self.kit_cb.get()
        if not val: return
            
        match = re.search(r"ID: (\d+)", val)
        if not match: return
        kit_id = int(match.group(1))
        
        kit = next((k for k in self._kits if k["id"] == kit_id), None)
        if not kit: return
        
        avisos = []
        for kit_item in kit["itens"]:
            p = next((x for x in self._prods if x["id"] == kit_item["produto_id"]), None)
            if not p: continue 
                
            qtd_pedida = kit_item["qtd"]
            qtd_ja_na_nota = sum(it["qtd"] for it in self.itens if it["id"] == p["id"])
            qtd_necessaria_total = qtd_pedida + qtd_ja_na_nota
            
            if qtd_necessaria_total > p["stock"]:
                avisos.append(f"{p['nome']} (Pede: {qtd_necessaria_total}, Tem: {p['stock']})")
                continue 
                
            encontrou = False
            for it in self.itens:
                if it["id"] == p["id"]:
                    it["qtd"] += qtd_pedida
                    encontrou = True
                    break
            
            if not encontrou:
                self.itens.append({"id":p["id"], "nome":p["nome"], "qtd":qtd_pedida, "preco":p["preco_venda"], "stock":p["stock"]})
                
        self._refresh()
        self.kit_cb.set("")
        
        obs_atual = self.e_obs.get().strip()
        nova_obs = f"Kit {kit['numero']}"
        if obs_atual:
            if nova_obs not in obs_atual:
                nova_obs = obs_atual + " | " + nova_obs
            else:
                nova_obs = obs_atual
                
        self.e_obs.delete(0, "end")
        self.e_obs.insert(0, nova_obs)
        
        if avisos:
            messagebox.showwarning("Stock Insuficiente no Kit", "Os seguintes produtos não foram adicionados por falta de stock:\n\n" + "\n".join(avisos))

    def _add(self):
        idx = self.prod_cb.get()
        try:
            i = next(j for j, p in enumerate(self._prods) if f"{p['nome']} (stock: {p['stock']})" == idx)
        except StopIteration: 
            messagebox.showerror("","Selecione um produto válido da lista.")
            return
            
        try: qtd = int(self.e_qtd.get())
        except: 
            messagebox.showerror("","Quantidade inválida.")
            return
            
        p = self._prods[i]
        if qtd > p["stock"]: 
            messagebox.showwarning("","Stock insuficiente.")
            return
            
        for it in self.itens:
            if it["id"] == p["id"]:
                it["qtd"] += qtd
                self._refresh()
                return
                
        self.itens.append({"id":p["id"], "nome":p["nome"], "qtd":qtd, "preco":p["preco_venda"], "stock":p["stock"]})
        self._refresh()

        self.prod_cb.set("") 
        self.e_qtd.delete(0, "end")
        self.e_qtd.insert(0, "1")

    def _refresh(self):
        tot=0; data=[]
        for it in self.itens:
            sub=it["qtd"]*it["preco"]; tot+=sub
            data.append((it["nome"],it["qtd"],fmt(it["preco"]),fmt(sub)))
        self._tbl.set_rows(data)
        self.lbl_tot.configure(text=f"Total: {fmt(tot)}")

    def _rem(self):
        i=self._tbl.get_selected_row()
        if i is not None: self.itens.pop(i); self._refresh()
    
    def _filter_revs(self, event):
        val = self.rev_cb.get().lower()
        all_names = [r["nome"] for r in self._revs]
        if val == "":
            self.rev_cb.configure(values=all_names)
        else:
            filtered = [n for n in all_names if val in n.lower()]
            self.rev_cb.configure(values=filtered)
            if filtered: self.rev_cb.focus()

    def _filter_prods(self, event):
        val = self.prod_cb.get().lower()
        all_prods = [f"{p['nome']} (stock: {p['stock']})" for p in self._prods]
        if val == "":
            self.prod_cb.configure(values=all_prods)
        else:
            filtered = [p for p in all_prods if val in p.lower()]
            self.prod_cb.configure(values=filtered)

    def _filter_kits(self, event):
        val = self.kit_cb.get().lower()
        all_kits = [f"Kit {k['numero']} (ID: {k['id']})" for k in self._kits]
        if val == "":
            self.kit_cb.configure(values=all_kits)
        else:
            filtered = [k for k in all_kits if val in k.lower()]
            self.kit_cb.configure(values=filtered)

    def _emitir(self):
        if not self.rev_cb.get(): messagebox.showerror("","Selecione revendedora."); return
        if not self.itens: messagebox.showerror("","Adicione pelo menos 1 item."); return
        rev_nome=self.rev_cb.get()
        rev=next((r for r in self._revs if r["nome"]==rev_nome),None)
        if not rev: return
        total=sum(i["qtd"]*i["preco"] for i in self.itens)
        
        db=get_db(); cur=db.cursor()
        
        if self.nota_edit:
            nid = self.nota_edit["id"]
            # 1. Repor o stock da nota antiga
            old_itens = cur.execute("SELECT produto_id, qtd_enviada FROM nota_itens WHERE nota_id=?", (nid,)).fetchall()
            for old in old_itens:
                cur.execute("UPDATE produtos SET stock=stock+? WHERE id=?", (old["qtd_enviada"], old["produto_id"]))
            
            # 2. Apagar itens antigos da nota
            cur.execute("DELETE FROM nota_itens WHERE nota_id=?", (nid,))
            
            # 3. Atualizar a nota em si
            cur.execute("UPDATE notas SET revendedora_id=?, observacoes=?, total_enviado=? WHERE id=?",
                        (rev["id"], self.e_obs.get(), total, nid))
        else:
            numero=f"N{datetime.now().strftime('%Y%m%d%H%M%S')}"
            cur.execute("INSERT INTO notas (numero,revendedora_id,observacoes,total_enviado) VALUES (?,?,?,?)",
                        (numero,rev["id"],self.e_obs.get(),total))
            nid=cur.lastrowid
            
        # 4. Inserir a nova lista de itens e voltar a descontar o stock
        for it in self.itens:
            cur.execute("INSERT INTO nota_itens (nota_id,produto_id,qtd_enviada,preco_venda) VALUES (?,?,?,?)",
                        (nid,it["id"],it["qtd"],it["preco"]))
            cur.execute("UPDATE produtos SET stock=stock-? WHERE id=?",(it["qtd"],it["id"]))
            
        db.commit(); db.close()
        self.app.pages["notas"]._load()
        self.app.pages["produtos"]._load()
        self.app.pages["dashboard"]._load()
        self.destroy()
        VerNotaDialog(self.master,self.app,nid).show()


class VerNotaDialog(ctk.CTkToplevel):
    def __init__(self,parent,app,nota_id):
        super().__init__(parent); self.app=app; self.nota_id=nota_id
        self.title("Detalhes da Nota"); self.geometry("800x640")
        self.configure(fg_color=SURF); self.grab_set()
        ctk.CTkLabel(self,text="A carregar…",text_color=MUTED).pack(pady=30)
        self.app.load_async(self._fetch, self._render)
        self._poll()

    def show(self): self.wait_window()

    def _fetch(self):
        db = get_db()
        nota = db.execute("""
            SELECT n.*, r.nome as rn, r.telefone as rtel, r.endereco as rend 
            FROM notas n 
            JOIN revendedoras r ON r.id = n.revendedora_id 
            WHERE n.id = ?""", (self.nota_id,)).fetchone()
        
        itens = db.execute("""
            SELECT ni.*, p.nome as pnome 
            FROM nota_itens ni 
            JOIN produtos p ON p.id = ni.produto_id 
            WHERE ni.nota_id = ?""", (self.nota_id,)).fetchall()
        db.close()
        return dict(nota), [dict(i) for i in itens]

    def _render(self,data):
        import gc
        for w in self.winfo_children(): 
            w.destroy()
        gc.collect()
        
        nota,itens=data
        
        hdr=ctk.CTkFrame(self,fg_color=SURF2,corner_radius=0,height=56)
        hdr.pack(fill="x", pady=(10, 0))
        hdr.pack(fill="x"); hdr.pack_propagate(False)
        ctk.CTkLabel(hdr,text=f"Nota {nota['numero']}",font=ctk.CTkFont(size=15,weight="bold"),text_color=TEXT).pack(side="left",padx=20,pady=14)
        sc=status_color(nota["status"])
        self.lbl_st=ctk.CTkLabel(hdr,text=nota["status"].upper(),font=ctk.CTkFont(size=10,weight="bold"),text_color=sc)
        self.lbl_st.pack(side="left",pady=14)

        info=ctk.CTkFrame(self,fg_color="transparent"); info.pack(fill="x",padx=20,pady=10)
        ctk.CTkLabel(info,text=f"Revendedora: {nota['rn']}",font=ctk.CTkFont(size=12),text_color=TEXT).grid(row=0,column=0,sticky="w")
        ctk.CTkLabel(info,text=f"Emitida: {nota['data_emissao'][:16]}",font=ctk.CTkFont(size=12),text_color=MUTED).grid(row=0,column=1,padx=20,sticky="w")
        ctk.CTkLabel(info,text=f"Total Enviado: {fmt(nota['total_enviado'])}",font=ctk.CTkFont(size=12,weight="bold"),text_color=GREEN).grid(row=1,column=0,sticky="w",pady=2)
        self.lbl_vend=ctk.CTkLabel(info,text=f"Total Vendido: {fmt(nota['total_vendido'])}",font=ctk.CTkFont(size=12,weight="bold"),text_color=WARN)
        self.lbl_vend.grid(row=1,column=1,padx=20,sticky="w")
        ctk.CTkLabel(info, text=f"Comissão (30%): {fmt(nota.get('valor_comissao', 0))}", font=ctk.CTkFont(size=12), text_color=GREEN).grid(row=2, column=0, sticky="w")
        ctk.CTkLabel(info, text=f"Valor Líquido: {fmt(nota.get('valor_receber', 0))}", font=ctk.CTkFont(size=12, weight="bold"), text_color=ACCENT).grid(row=2, column=1, padx=20, sticky="w")
        
        ctk.CTkLabel(self,text="Itens",font=ctk.CTkFont(size=12,weight="bold"),text_color=TEXT).pack(padx=20,anchor="w")
        cols=("Produto","Env.","Vend.","Dev.","Preço","Subtotal","✓")
        widths=[220,55,55,55,95,95,40]
        tbl=FlatTable(self,cols,widths,height=180)
        tbl.pack(fill="x",padx=20,pady=(4,8))
        tbl.set_rows([(it["pnome"],it["qtd_enviada"],it["qtd_vendida"],it["qtd_devolvida"],
                       fmt(it["preco_venda"]),fmt(it["qtd_enviada"]*it["preco_venda"]),
                       "✓" if it["confirmado"] else "✗") for it in itens])
                       
        btnf = ctk.CTkFrame(self, fg_color="transparent")
        btnf.pack(fill="x", padx=20, pady=16)
        
        self._nota_cache=nota; self._itens_cache=itens
        
        if nota["status"] != "fechada":
            btn(btnf, "📝 Fechar Nota", self._abrir_fechamento, color=WARN, width=140, height=30).pack(side="left", padx=(0,8))
            # NOVO: Botão de Editar se a nota ainda não foi fechada
            btn(btnf, "✏️ Editar", self._editar, color=ACCENT, width=100, height=30).pack(side="left", padx=(0,8))

        btn(btnf, "📋 Duplicar", self._duplicar, color="#8b5cf6", width=110, height=30).pack(side="left", padx=(0,8))
        btn(btnf,"🖨️ Imprimir",lambda: self._print(nota,itens),color=ACCENT,width=110,height=30).pack(side="left",padx=(0,8))
        btn(btnf,"🔄 Atualizar",self._refresh_btn,color=SURF2,width=100,height=30).pack(side="left")
        btn(btnf, "🗑️ Apagar", self._apagar_nota, color=DANGER, width=90, height=30).pack(side="right", padx=(8,0))

    def _editar(self):
        # Guardamos a informação na memória antes de fechar
        app_ref = self.app
        master_ref = self.master
        itens_ref = self._itens_cache
        nota_ref = self._nota_cache
        
        # 1º: Fechamos a janela de visualização antiga
        self.destroy()
        
        # 2º: Abrimos a janela de edição limpa
        EmitirDialog(master_ref, app_ref, itens_duplicar=itens_ref, nota_edit=nota_ref).show()

    def _duplicar(self):
        app_ref = self.app
        master_ref = self.master
        itens_ref = self._itens_cache
        
        self.destroy()
        
        EmitirDialog(master_ref, app_ref, itens_duplicar=itens_ref).show()

    def _apagar_nota(self):
        if not messagebox.askyesno("Confirmar Exclusão", f"Tem a certeza que deseja apagar a nota {self._nota_cache['numero']}?\n\nEsta ação é irreversível e o stock será reposto automaticamente."):
            return
            
        db = get_db()
        try:
            itens = db.execute("SELECT produto_id, qtd_enviada, qtd_vendida FROM nota_itens WHERE nota_id=?", (self.nota_id,)).fetchall()
            status = self._nota_cache["status"]
            
            for it in itens:
                if status == "fechada":
                    qtd_repor = it["qtd_vendida"] or 0
                else:
                    qtd_repor = it["qtd_enviada"] or 0
                    
                if qtd_repor > 0:
                    db.execute("UPDATE produtos SET stock=stock+? WHERE id=?", (qtd_repor, it["produto_id"]))
            
            db.execute("DELETE FROM nota_itens WHERE nota_id=?", (self.nota_id,))
            db.execute("DELETE FROM notas WHERE id=?", (self.nota_id,))
            db.commit()
            messagebox.showinfo("Sucesso", "Nota apagada com sucesso e stock reposto!")
            
            self.app.pages["notas"]._load()
            self.app.pages["produtos"]._load()
            self.app.pages["dashboard"]._load()
            self.destroy()
            
        except Exception as e:
            messagebox.showerror("Erro", f"Ocorreu um erro ao apagar a nota:\n{e}")
        finally:
            db.close()

    def _abrir_fechamento(self):
        FecharNotaDialog(self, self.app, self.nota_id).show()

    def _refresh_btn(self):
        self.app.load_async(self._fetch,self._render)

    def _poll(self):
        def _check():
            try:
                import requests as req
                r=req.get(f"http://127.0.0.1:{PORT}/api/nota/{self.nota_id}/status",timeout=2)
                if r.ok:
                    d=r.json()
                    if hasattr(self,"lbl_st"):
                        self.after(0,lambda: self.lbl_st.configure(text=d["status"].upper(),text_color=status_color(d["status"])))
                    if hasattr(self,"lbl_vend") and d["total_vendido"]:
                        self.after(0,lambda: self.lbl_vend.configure(text=f"Total Vendido: {fmt(d['total_vendido'])}"))
            except: pass
        if self.winfo_exists():
            threading.Thread(target=_check,daemon=True).start()
            self.after(6000,self._poll)

    def _print(self,nota,itens):
        linhas=""; total=0
        for it in itens:
            soma=it["qtd_enviada"]*it["preco_venda"]; total+=soma
            linhas+=f"<tr><td>{it['pnome']}</td><td class='c'>{it['qtd_enviada']}</td><td class='c'>____</td><td class='c'>____</td><td class='r'>€&nbsp;{it['preco_venda']:.2f}</td><td class='r'>€&nbsp;{soma:.2f}</td></tr>\n"
        
        html=f"""<!DOCTYPE html><html lang="pt"><head><meta charset="UTF-8">
<title>Nota {nota['numero']}</title>
<style>
@page{{size:A4;margin:14mm 12mm}}*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:Arial,sans-serif;font-size:10pt;color:#111}}
.top{{display:flex;align-items:flex-start;justify-content:space-between;margin-bottom:10px}}
.top-left h1{{font-size:20pt;font-weight:900;letter-spacing:.08em;text-transform:uppercase}}
.top-left .sub{{font-size:8.5pt;color:#555;margin-top:2px}}
.top-right{{text-align:center;margin-left:16px; margin-top: 10px;}}
.top-right .ql{{font-size:9pt;font-weight:bold;color:#111;margin-top:3px;border:1px solid #ccc;padding:8px;border-radius:4px;}}
.info{{display:grid;grid-template-columns:1fr 1fr;gap:4px 20px;border:1px solid #ccc;
       padding:7px 10px;border-radius:4px;margin-bottom:10px;font-size:9pt}}
.field{{display:flex;gap:6px;align-items:baseline}}
.lbl{{font-weight:700;white-space:nowrap}}.val{{border-bottom:1px solid #bbb;flex:1;min-width:70px}}
table{{width:100%;border-collapse:collapse;margin-bottom:8px}}
th{{background:#1a1a1a;color:#fff;font-size:8pt;padding:5px;text-transform:uppercase;letter-spacing:.04em}}
td{{padding:3.5px 5px;font-size:9pt;border-bottom:1px solid #e8e8e8}}
tr:nth-child(even) td{{background:#f7f7f7}}
.c{{text-align:center}}.r{{text-align:right}}
.tot td{{font-weight:700;font-size:10pt;border-top:2px solid #111;border-bottom:none;padding-top:6px;background:#fff!important}}
.footer{{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-top:8px}}
.box{{border:1px solid #ccc;border-radius:4px;padding:8px 10px;font-size:9pt}}
.bt{{font-size:7.5pt;font-weight:700;text-transform:uppercase;letter-spacing:.06em;color:#555;margin-bottom:6px}}
.sl{{border-bottom:1px solid #999;margin-top:22px}}.sl2{{font-size:7.5pt;color:#777;margin-top:3px}}
.st{{margin-top:8px;width:100%;border-collapse:collapse;font-size:8pt}}
.st th,.st td{{border:1px solid #ccc;padding:3px 5px;text-align:center}}
.st thead th{{background:#eee;font-weight:700}}
@media print{{body{{-webkit-print-color-adjust:exact;print-color-adjust:exact}}}}
</style></head><body>
<div class="top">
  <div class="top-left"><h1>PEDIDO</h1>
    <div class="sub">Nota&nbsp;Nº&nbsp;<strong>{nota['numero']}</strong>&nbsp;·&nbsp;{nota['data_emissao'][:16]}</div>
  </div>
  <div class="top-right">
    <div class="ql">Ficha de Controlo</div>
  </div>
</div>
<div class="info">
  <div class="field"><span class="lbl">Nome:</span><span class="val">{nota.get('rn','')}</span></div>
  <div class="field"><span class="lbl">Telemóvel:</span><span class="val">{nota.get('rtel','') or ''}</span></div>
  <div class="field"><span class="lbl">Morada:</span><span class="val">{nota.get('rend','') or ''}</span></div>
  <div class="field" style="grid-column: span 2;"><span class="lbl">Obs:</span><span class="val">{nota.get('observacoes','') or ''}</span></div>
</div>
<table><thead><tr><th style="text-align:left;width:40%">Artigo</th>
<th style="width:10%">Entregue</th><th style="width:7%">D</th><th style="width:7%">V</th>
<th style="width:18%">P.Unit (€)</th><th style="width:18%">Soma (€)</th></tr></thead>
<tbody>{linhas}<tr class="tot"><td colspan="5" class="r">TOTAL</td><td class="r">€&nbsp;{total:.2f}</td></tr>
</tbody></table>
<div class="footer">
  <div class="box"><div class="bt">Retorno</div>Voltarei dia: _____ / _____ / _________
    <div class="sl"></div><div class="sl2">Assinatura da Revendedora</div></div>
  <div class="box" style="text-align:center; padding-top:15px;">
    <div class="bt" style="font-size:10pt;">Dúvidas ou Assistência</div>
    <div style="font-size:13pt; font-weight:bold; margin-top:8px; color:#111;">Tatiane</div>
    <div style="font-size:14pt; font-weight:bold; margin-top:4px; color:#333;">📞 913 699 267</div>
  </div>
</div>
<script>window.onload=function(){{window.print();}}</script>
</body></html>"""
        import tempfile, webbrowser
        tmp=tempfile.NamedTemporaryFile(suffix=".html",delete=False,mode="w",encoding="utf-8")
        tmp.write(html); tmp.close(); webbrowser.open(f"file://{tmp.name}")

# ══════════════════════════════════════════════════════════════════════════════
# Relatórios
# ══════════════════════════════════════════════════════════════════════════════
class RelatoriosPage(BasePage):
    def _build(self):
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.pack(fill="x", padx=24, pady=(20, 8))
        ctk.CTkLabel(head, text="Relatórios", font=ctk.CTkFont(size=20, weight="bold"),
                     text_color=TEXT).pack(side="left")
        
        btn(head, "🔄", self._refresh, color=SURF2, width=36, height=30).pack(side="right")

        self._tab = ctk.CTkTabview(self, fg_color=SURF, segmented_button_fg_color=SURF2,
                                   segmented_button_selected_color=ACCENT,
                                   segmented_button_selected_hover_color=_darken(ACCENT),
                                   command=self._load) 
        self._tab.pack(fill="both", expand=True, padx=24, pady=(0, 16))
        
        for t in ["Por Revendedora", "Por Produto", "Histórico"]: 
            self._tab.add(t)
        
        self._built_tabs = set()

    def _refresh(self):
        """Limpa o cache de tabs construídas e recarrega a atual."""
        self._built_tabs.clear()
        for t in ["Por Revendedora", "Por Produto", "Histórico"]:
            tab_obj = self._tab.tab(t)
            for widget in tab_obj.winfo_children():
                widget.destroy()
        self._load()

    def _load(self):
        tab = self._tab.get()
        if tab not in self._built_tabs:
            self._built_tabs.add(tab)
            {"Por Revendedora": self._tab_rev, 
             "Por Produto": self._tab_prod, 
             "Histórico": self._tab_hist}[tab]()

    def _tab_rev(self):
        p = self._tab.tab("Por Revendedora")
        cols = ("Revendedora", "Notas", "T. Enviado", "T. Vendido", "Comissão", "Líquido", "% Venda")
        widths = [160, 60, 110, 110, 110, 110, 80]
        
        tbl = FlatTable(p, cols, widths)
        tbl.pack(fill="both", expand=True, padx=10, pady=10)
        
        def _get():
            db = get_db()
            rows = db.execute("""
                SELECT 
                    r.nome,
                    COUNT(n.id) as qn,
                    COALESCE(SUM(n.total_enviado), 0) as env,
                    COALESCE(SUM(n.total_vendido), 0) as vend,
                    COALESCE(SUM(n.valor_comissao), 0) as com,
                    COALESCE(SUM(n.valor_receber), 0) as liq
                FROM revendedoras r 
                LEFT JOIN notas n ON n.revendedora_id = r.id AND n.status = 'fechada'
                WHERE r.ativa = 1 
                GROUP BY r.id 
                ORDER BY vend DESC
            """).fetchall()
            db.close()
            return [dict(r) for r in rows]

        def _done(rows):
            tbl.set_rows([
                (
                    r["nome"], 
                    r["qn"], 
                    fmt(r["env"]), 
                    fmt(r["vend"]),
                    fmt(r["com"]), 
                    fmt(r["liq"]),
                    f"{(r['vend']/r['env']*100 if r['env'] > 0 else 0):.1f}%"
                ) for r in rows
            ])

        self.load_async(_get, _done)

    def _tab_prod(self):
        p=self._tab.tab("Por Produto")
        cols=("Produto","Stock","Qtd Vend.","Qtd Env.","Receita","% Conv.")
        tbl=FlatTable(p,cols,[220,75,90,90,110,80]); tbl.pack(fill="both",expand=True,padx=10,pady=10)
        def _get():
            db=get_db()
            rows=db.execute("""SELECT p.nome,p.stock,
                COALESCE(SUM(ni.qtd_vendida),0) as qv,COALESCE(SUM(ni.qtd_enviada),0) as qe,
                COALESCE(SUM(ni.qtd_vendida*ni.preco_venda),0) as rec
                FROM produtos p LEFT JOIN nota_itens ni ON ni.produto_id=p.id
                LEFT JOIN notas n ON n.id=ni.nota_id AND n.status='fechada'
                WHERE p.ativo=1 GROUP BY p.id ORDER BY qv DESC""").fetchall()
            db.close(); return [dict(r) for r in rows]
        def _done(rows):
            tbl.set_rows([(r["nome"],r["stock"],r["qv"],r["qe"],fmt(r["rec"]),
                           f"{r['qv']/r['qe']*100:.1f}%" if r["qe"] else "0%") for r in rows])
        self.load_async(_get,_done)

    def _tab_hist(self):
        p=self._tab.tab("Histórico")
        cols=("Número","Revendedora","Status","Emitida","Fechamento","Enviado","Vendido","Comissão","Líquido")
        tbl=FlatTable(p,cols,[120,160,90,90,90,110,100,100,100]); tbl.pack(fill="both",expand=True,padx=10,pady=10)
        def _get():
            db=get_db()
            rows = db.execute("""
                SELECT n.*, r.nome as rn 
                FROM notas n
                JOIN revendedoras r ON r.id = n.revendedora_id 
                ORDER BY n.data_emissao DESC
            """).fetchall()
            db.close()
            return [dict(r) for r in rows]
        def _done(rows):
            res = []
            for n in rows:
                def f_dt(d): return f"{d[8:10]}/{d[5:7]}" if d else "—"
                
                res.append((
                    n["numero"], n["rn"], n["status"].upper(),
                    f_dt(n.get("data_emissao")),
                    f_dt(n.get("data_fechamento")),
                    fmt(n.get("total_enviado", 0)),
                    fmt(n.get("total_vendido", 0)),
                    fmt(n.get("valor_comissao", 0)),
                    fmt(n.get("valor_receber", 0))
                ))
            tbl.set_rows(res)
        self.load_async(_get,_done)

class StockInputDialog(ctk.CTkToplevel):
    def __init__(self, parent, title, text):
        super().__init__(parent)
        self.title(title)
        self.geometry("340x220")
        self.resizable(False, False)
        self.configure(fg_color=SURF) 
        self.transient(parent)
        self.grab_set()
        
        self.result = None

        ctk.CTkLabel(self, text=text, font=ctk.CTkFont(size=13, weight="bold"), 
                     text_color=TEXT, wraplength=300).pack(pady=(20, 10))
        
        self.entry = entry(self, placeholder="Quantidade", width=280)
        self.entry.pack(pady=10)
        self.entry.focus_set()

        btn(self, "Confirmar", self._ok, color=ACCENT, width=280, height=40).pack(pady=20)
        
        self.bind("<Return>", lambda e: self._ok())
        self.bind("<Escape>", lambda e: self.destroy())

    def _ok(self):
        self.result = self.entry.get()
        self.destroy()

    def get_input(self):
        self.master.wait_window(self)
        return self.result

class FecharNotaDialog(ctk.CTkToplevel):
    def __init__(self, parent, app, nota_id):
        super().__init__(parent)
        self.app = app
        self.nota_id = nota_id
        self.title("Fechamento de Nota")
        self.geometry("700x650")
        self.configure(fg_color=SURF)
        self.grab_set()
        
        self.itens_vars = []
        self.comissao_var = ctk.StringVar(value="30")
        
        self._load_data()

    def show(self): 
        self.wait_window()

    def _load_data(self):
        db = get_db()
        nota_row = db.execute("SELECT * FROM notas WHERE id=?", (self.nota_id,)).fetchone()
        self.nota = dict(nota_row) if nota_row else {}
        
        itens_rows = db.execute("""
            SELECT ni.*, p.nome as pnome 
            FROM nota_itens ni 
            JOIN produtos p ON p.id=ni.produto_id 
            WHERE ni.nota_id=?
        """, (self.nota_id,)).fetchall()
        
        self.itens = [dict(i) for i in itens_rows]
        
        db.close()
        self._build_ui()
        self._recalc()

    def _build_ui(self):
        ctk.CTkLabel(self, text=f"Fechar Nota {self.nota['numero']}", font=ctk.CTkFont(size=18, weight="bold"), text_color=TEXT).pack(pady=(20,10))
        
        ctk.CTkLabel(self, text="Registe a quantidade vendida de cada artigo:", font=ctk.CTkFont(size=12), text_color=MUTED).pack(padx=20, anchor="w")
        
        sf = ctk.CTkScrollableFrame(self, fg_color=BG, height=280)
        sf.pack(fill="x", padx=20, pady=10)
        
        hdr = ctk.CTkFrame(sf, fg_color="transparent")
        hdr.pack(fill="x", pady=(0, 10))
        ctk.CTkLabel(hdr, text="Produto", width=220, anchor="w", font=ctk.CTkFont(weight="bold")).pack(side="left")
        ctk.CTkLabel(hdr, text="Enviado", width=80, font=ctk.CTkFont(weight="bold")).pack(side="left")
        ctk.CTkLabel(hdr, text="Vendido", width=80, font=ctk.CTkFont(weight="bold"), text_color=WARN).pack(side="left")
        ctk.CTkLabel(hdr, text="P. Unit.", width=80, font=ctk.CTkFont(weight="bold")).pack(side="left")

        for it in self.itens:
            row = ctk.CTkFrame(sf, fg_color=SURF2, height=40)
            row.pack(fill="x", pady=2)
            
            ctk.CTkLabel(row, text=it["pnome"], width=220, anchor="w").pack(side="left", padx=10)
            ctk.CTkLabel(row, text=str(it["qtd_enviada"]), width=80).pack(side="left")
            
            sv = ctk.StringVar(value=str(it.get("qtd_vendida") or 0)) 
            sv.trace_add("write", lambda *args, it=it, sv=sv: self._recalc())
            
            e = ctk.CTkEntry(row, textvariable=sv, width=60, justify="center", fg_color=BG, text_color=TEXT)
            e.pack(side="left", padx=10)
            
            ctk.CTkLabel(row, text=fmt(it["preco_venda"]), width=80).pack(side="left")
            
            self.itens_vars.append((it, sv))

        tot_frame = ctk.CTkFrame(self, fg_color=SURF2)
        tot_frame.pack(fill="x", padx=20, pady=10)
        
        com_frame = ctk.CTkFrame(tot_frame, fg_color="transparent")
        com_frame.pack(pady=10)
        ctk.CTkLabel(com_frame, text="Comissão da Revendedora (%):", font=ctk.CTkFont(size=14)).pack(side="left", padx=10)
        
        self.comissao_var.trace_add("write", lambda *args: self._recalc())
        ce = ctk.CTkEntry(com_frame, textvariable=self.comissao_var, width=70, justify="center", font=ctk.CTkFont(size=14, weight="bold"))
        ce.pack(side="left")
        
        self.lbl_vendido = ctk.CTkLabel(tot_frame, text="Total Vendido: € 0.00", font=ctk.CTkFont(size=14))
        self.lbl_vendido.pack(pady=2)
        
        self.lbl_comissao = ctk.CTkLabel(tot_frame, text="Valor Comissão: € 0.00", font=ctk.CTkFont(size=14), text_color=WARN)
        self.lbl_comissao.pack(pady=2)
        
        self.lbl_liquido = ctk.CTkLabel(tot_frame, text="Líquido a Receber: € 0.00", font=ctk.CTkFont(size=18, weight="bold"), text_color=GREEN)
        self.lbl_liquido.pack(pady=10)

        btnf = ctk.CTkFrame(self, fg_color="transparent")
        btnf.pack(fill="x", padx=20, pady=10)
        btn(btnf, "Cancelar", self.destroy, color=MUTED, width=120).pack(side="left", padx=10)
        btn(btnf, "✅ Registar e Fechar Nota", self._salvar, color=GREEN, width=220, height=40).pack(side="right", padx=10)

    def _recalc(self):
        total_vendido = 0
        for it, sv in self.itens_vars:
            val_str = sv.get()
            if not val_str.isdigit():
                continue
            qtd = int(val_str)
            if qtd > it["qtd_enviada"]:
                sv.set(str(it["qtd_enviada"]))
                qtd = it["qtd_enviada"]
            
            total_vendido += qtd * it["preco_venda"]
        
        try: perc = float(self.comissao_var.get().replace(",", "."))
        except: perc = 0
        
        comissao = total_vendido * (perc / 100)
        liquido = total_vendido - comissao

        if hasattr(self, 'lbl_vendido'):
            self.lbl_vendido.configure(text=f"Total Vendido: {fmt(total_vendido)}")
            self.lbl_comissao.configure(text=f"Valor Comissão ({perc}%): {fmt(comissao)}")
            self.lbl_liquido.configure(text=f"Líquido a Receber: {fmt(liquido)}")

    def _salvar(self):
        db = get_db()
        total_vendido = 0
        
        for it, sv in self.itens_vars:
            try: qtd = int(sv.get())
            except: qtd = 0
            
            if qtd > it["qtd_enviada"]: qtd = it["qtd_enviada"]
            
            dev = it["qtd_enviada"] - qtd 
            total_vendido += qtd * it["preco_venda"]
            
            db.execute("UPDATE nota_itens SET qtd_vendida=?, qtd_devolvida=?, confirmado=1 WHERE id=?", (qtd, dev, it["id"]))
            db.execute("UPDATE produtos SET stock=stock+? WHERE id=?", (dev, it["produto_id"]))

        try: perc = float(self.comissao_var.get().replace(",", "."))
        except: perc = 0
        
        comissao = total_vendido * (perc / 100)
        liquido = total_vendido - comissao

        db.execute('''UPDATE notas 
                      SET status='fechada', data_fechamento=datetime('now','localtime'), 
                          total_vendido=?, valor_comissao=?, valor_receber=? 
                      WHERE id=?''', 
                   (total_vendido, comissao, liquido, self.nota_id))

        from datetime import datetime
        data_sql = datetime.now().strftime("%Y-%m-%d")
        desc_caixa = f"Recebimento da Nota {self.nota['numero']}"
        db.execute("INSERT INTO fluxo_caixa (tipo, descricao, valor, data) VALUES (?,?,?,?)", 
                   ("receita", desc_caixa, liquido, data_sql))
        
        db.commit()
        db.close()
        
        self.app.pages["notas"]._load()
        self.app.pages["produtos"]._load()
        self.app.pages["dashboard"]._load()
        
        self.destroy()
        if isinstance(self.master, VerNotaDialog):
            self.master._refresh_btn()

# ══════════════════════════════════════════════════════════════════════════════
# Fluxo de Caixa
# ══════════════════════════════════════════════════════════════════════════════
class CaixaPage(BasePage):
    def _build(self):
        self.page_header("Fluxo de Caixa", "+ Nova Transação", lambda: CaixaDialog(self, self.app).show())
        
        # Filtro Mensal
        ff = ctk.CTkFrame(self, fg_color="transparent")
        ff.pack(fill="x", padx=24, pady=(0, 16))
        ctk.CTkLabel(ff, text="Relatório do Mês:", font=ctk.CTkFont(size=12, weight="bold"), text_color=TEXT).pack(side="left", padx=(0, 10))
        self.mes_cb = ctk.CTkComboBox(ff, values=["Todos"], width=150, command=self._load, fg_color=SURF2, border_color=BORDER, text_color=TEXT)
        self.mes_cb.pack(side="left")
        
        # Dashboard de KPIs
        kf = ctk.CTkFrame(self, fg_color="transparent")
        kf.pack(fill="x", padx=24, pady=(0, 16))
        self._kpis = []
        for i, (l, color) in enumerate([("Saldo do Período", TEXT), ("Receitas (+)", GREEN), ("Despesas (-)", DANGER)]):
            c = card(kf)
            c.grid(row=0, column=i, padx=(0, 12), sticky="nsew")
            kf.columnconfigure(i, weight=1)
            lv = ctk.CTkLabel(c, text="€ 0.00", font=ctk.CTkFont(size=22, weight="bold"), text_color=color)
            lv.pack(padx=16, pady=(16, 4), anchor="w")
            ctk.CTkLabel(c, text=l, font=ctk.CTkFont(size=11), text_color=MUTED).pack(padx=16, anchor="w", pady=(0, 16))
            self._kpis.append(lv)
        
        # Tabela de Histórico
        ctk.CTkLabel(self, text="Histórico de Lançamentos", font=ctk.CTkFont(size=13, weight="bold"), text_color=TEXT).pack(padx=24, anchor="w", pady=(10, 6))
        self.action_bar(self, [("🗑️ Apagar Registo", self._apagar, DANGER)])
        cols = ("Data", "Tipo", "Descrição", "Valor")
        widths = [100, 100, 380, 120]
        self._table = FlatTable(self, cols, widths)
        self._table.pack(fill="both", expand=True, padx=24, pady=(0, 16))
        self._all_rows = []

    def _load(self, *_):
        def _get():
            db = get_db()
            meses_db = db.execute("SELECT DISTINCT substr(data, 1, 7) as mes FROM fluxo_caixa ORDER BY mes DESC").fetchall()
            meses = [m["mes"] for m in meses_db if m["mes"]]
            
            filtro_val = self.mes_cb.get() if hasattr(self, 'mes_cb') else "Todos"
            
            filtro_sql = None
            if filtro_val != "Todos" and "/" in filtro_val:
                mo, y = filtro_val.split("/")
                filtro_sql = f"{y}-{mo}"

            where_clause = ""
            params = []
            if filtro_sql:
                where_clause = " WHERE substr(data, 1, 7) = ?"
                params = [filtro_sql]
            else:
                filtro_val = "Todos"
                
            rows = db.execute(f"SELECT * FROM fluxo_caixa {where_clause} ORDER BY data DESC, id DESC", params).fetchall()
            
            q_rec = f"SELECT COALESCE(SUM(valor), 0) FROM fluxo_caixa WHERE tipo='receita' {'AND substr(data, 1, 7) = ?' if filtro_sql else ''}"
            rec = db.execute(q_rec, params).fetchone()[0]
            
            q_desp = f"SELECT COALESCE(SUM(valor), 0) FROM fluxo_caixa WHERE tipo='despesa' {'AND substr(data, 1, 7) = ?' if filtro_sql else ''}"
            desp = db.execute(q_desp, params).fetchone()[0]
            
            db.close()
            return [dict(r) for r in rows], rec, desp, meses, filtro_val
            
        self.load_async(_get, self._populate)
        
    def _populate(self, data):
        rows, rec, desp, meses_db, filtro_atual = data
        
        cb_values = ["Todos"]
        for m in meses_db:
            if len(m) == 7:
                y, mo = m.split("-")
                cb_values.append(f"{mo}/{y}")
                
        if hasattr(self, 'mes_cb'):
            self.mes_cb.configure(values=cb_values)
            if filtro_atual not in cb_values:
                self.mes_cb.set("Todos")
            else:
                self.mes_cb.set(filtro_atual)
                
        saldo = rec - desp
        self._kpis[0].configure(text=fmt(saldo), text_color=GREEN if saldo >= 0 else DANGER)
        self._kpis[1].configure(text=fmt(rec))
        self._kpis[2].configure(text=fmt(desp))
        
        self._all_rows = rows
        table_data = []
        for r in rows:
            d = r["data"]
            d_fmt = f"{d[8:10]}/{d[5:7]}/{d[0:4]}" if len(d)>=10 else d
            tipo = "⬆ Receita" if r["tipo"] == "receita" else "⬇ Despesa"
            table_data.append((d_fmt, tipo, r["descricao"], fmt(r["valor"])))
        self._table.set_rows(table_data)

    def _apagar(self):
        i = self._table.get_selected_row()
        if i is None: 
            messagebox.showwarning("", "Selecione um registo para apagar.")
            return
        reg = self._all_rows[i]
        
        if messagebox.askyesno("Confirmar", f"Apagar o registo: {reg['descricao']}?"):
            db = get_db()
            db.execute("DELETE FROM fluxo_caixa WHERE id=?", (reg["id"],))
            db.commit(); db.close()
            self._load()

class CaixaDialog(ctk.CTkToplevel):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.title("Nova Transação")
        self.geometry("400x450")
        self.resizable(False, False)
        self.configure(fg_color=SURF)
        self._build()
        self.grab_set()

    def show(self): 
        self.wait_window()

    def _build(self):
        ctk.CTkLabel(self, text="Nova Transação", font=ctk.CTkFont(size=15, weight="bold"), text_color=TEXT).pack(padx=20, pady=(18, 14), anchor="w")
        
        self.tipo_var = ctk.StringVar(value="receita")
        rb_f = ctk.CTkFrame(self, fg_color="transparent")
        rb_f.pack(fill="x", padx=20, pady=(0, 10))
        ctk.CTkRadioButton(rb_f, text="⬆ Receita", variable=self.tipo_var, value="receita", fg_color=GREEN).pack(side="left", padx=(0, 15))
        ctk.CTkRadioButton(rb_f, text="⬇ Despesa", variable=self.tipo_var, value="despesa", fg_color=DANGER).pack(side="left")
        
        ctk.CTkLabel(self, text="Data (DD/MM/AAAA) *", font=ctk.CTkFont(size=11), text_color=MUTED).pack(padx=20, anchor="w")
        self.e_data = entry(self, placeholder="DD/MM/AAAA", width=360)
        self.e_data.insert(0, datetime.now().strftime("%d/%m/%Y"))
        self.e_data.pack(padx=20, pady=(2, 10))

        ctk.CTkLabel(self, text="Descrição *", font=ctk.CTkFont(size=11), text_color=MUTED).pack(padx=20, anchor="w")
        self.e_desc = entry(self, placeholder="Ex: Combustível, Recebimento Nota 4...", width=360)
        self.e_desc.pack(padx=20, pady=(2, 10))
        
        ctk.CTkLabel(self, text="Valor (€) *", font=ctk.CTkFont(size=11), text_color=MUTED).pack(padx=20, anchor="w")
        self.e_valor = entry(self, placeholder="0.00", width=360)
        self.e_valor.pack(padx=20, pady=(2, 15))
        
        btn(self, "💾 Salvar Transação", self._save, color=ACCENT, width=360, height=42).pack(padx=20, pady=10)

    def _save(self):
        desc = self.e_desc.get().strip()
        data_str = self.e_data.get().strip()
        
        try:
            d_obj = datetime.strptime(data_str, "%d/%m/%Y")
            data_sql = d_obj.strftime("%Y-%m-%d")
        except ValueError:
            messagebox.showerror("Erro de Data", "Formato de data inválido.\nPor favor, use o formato DD/MM/AAAA (exemplo: 18/08/2026).")
            return
            
        try: 
            val = float(self.e_valor.get().replace(",", "."))
        except: 
            messagebox.showerror("", "O valor inserido é inválido.")
            return
            
        if not desc: 
            messagebox.showerror("", "A descrição é obrigatória.")
            return
            
        if val <= 0:
            messagebox.showerror("", "O valor tem de ser maior que zero.")
            return
            
        db = get_db()
        db.execute("INSERT INTO fluxo_caixa (tipo, descricao, valor, data) VALUES (?,?,?,?)", 
                   (self.tipo_var.get(), desc, val, data_sql))
        db.commit(); db.close()
        
        self.app.pages["caixa"]._load()
        self.destroy()

# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    init_db()
    app = App()
    app.mainloop()