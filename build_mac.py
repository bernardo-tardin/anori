#!/usr/bin/env python3
"""
build_mac.py — Gera ANORI.app para Mac
Executa uma vez: python3 build_mac.py
"""
import subprocess, sys, os, shutil

ROOT = os.path.dirname(os.path.abspath(__file__))

def run(cmd):
    print(f"\n▶ {' '.join(cmd)}\n")
    r = subprocess.run(cmd, cwd=ROOT)
    if r.returncode != 0: print("❌ Falhou."); sys.exit(1)

for d in ["build","dist"]:
    p = os.path.join(ROOT, d)
    if os.path.exists(p): shutil.rmtree(p); print(f"🗑  {d}/ removido")

cmd = [
    sys.executable, "-m", "PyInstaller", "--noconfirm", "--windowed", "--onedir",
    "--name", "ANORI",
    "--osx-bundle-identifier", "com.ANORI.gestao",
    "--icon=icone.icns",
    "--hidden-import", "database",       # ADICIONADO PARA GARANTIR A BD
    "--hidden-import", "server",         # ADICIONADO PARA GARANTIR O SERVIDOR FLASK
    "--hidden-import", "customtkinter",
    "--hidden-import", "PIL._tkinter_finder",
    "--hidden-import", "flask", "--hidden-import", "werkzeug",
    "--hidden-import", "werkzeug.serving", "--hidden-import", "werkzeug.routing",
    "--hidden-import", "jinja2", "--hidden-import", "click",
    "--hidden-import", "matplotlib", "--hidden-import", "matplotlib.backends.backend_tkagg",
    "--hidden-import", "matplotlib.backends.backend_agg",
    "--hidden-import", "sqlite3",
    "--collect-all", "customtkinter",
    "--exclude-module", "PyQt5", "--exclude-module", "PyQt6",
    "--exclude-module", "scipy", "--exclude-module", "pandas",
    "main.py"
]
run(cmd)

# Criar pastas persistentes dentro do .app
contents = os.path.join(ROOT, "dist", "ANORI.app", "Contents", "MacOS")
for d in ["data","qrcodes"]:
    os.makedirs(os.path.join(contents,d), exist_ok=True)
    print(f"📁 {d}/ criado")

print("""
╔══════════════════════════════════════════════════════╗
║  ✅  Build concluído!                                ║
║                                                      ║
║  App: dist/ANORI.app                              ║
║                                                      ║
║  Primeira abertura no Mac:                           ║
║  Clique direito → Abrir → Abrir                      ║
╚══════════════════════════════════════════════════════╝
""")