"""Read-only preflight for the local EproAgent demo. No AI or message sending."""
import argparse
import importlib.util
import json
import math
import os
import socket
import sys
import urllib.request
from pathlib import Path
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent
FILES = ('portal.py','operations.py','operational_intelligence.py','telegram.py','mission_worker.py','mission_control.py','mission_control.html','templates/login.html','templates/dashboard.html','templates/base.html')
MODULES = ('fastapi','uvicorn','jinja2','multipart','itsdangerous','dotenv','reportlab','pymupdf','playwright','claude_agent_sdk','requests','httpx')


def limits(cfg):
    try:
        budget = float(cfg.get('EPRO_AGENT_MAX_BUDGET_USD','0.50'))
        turns = int(cfg.get('EPRO_AGENT_MAX_TURNS','12'))
        threshold = int(cfg.get('EPRO_STOCK_CRITICAL_THRESHOLD','5'))
        return math.isfinite(budget) and budget > 0 and 1 <= turns <= 30 and 0 <= threshold <= 1000000
    except (ValueError, TypeError, OverflowError):
        return False


def local_probe(port, path):
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f'http://127.0.0.1:{port}{path}',timeout=4) as r:
            return r.status == 200
    except Exception:
        return False


def port_free(port):
    with socket.socket() as s:
        try:
            s.bind(('127.0.0.1',port))
            return True
        except OSError:
            return False


def inspect(browser=False, live=False, startup=False, telegram=False):
    cfg = {**dotenv_values(ROOT/'.env'), **os.environ}
    rows=[]
    def add(name,ok,required=True):
        rows.append({'check':name,'status':'OK' if ok else ('FAIL' if required else 'WARN')})
    add('Python >= 3.10',sys.version_info >= (3,10))
    add('Arquivos do aplicativo',all((ROOT/x).is_file() for x in FILES))
    for m in MODULES: add('Dependencia '+m,importlib.util.find_spec(m) is not None)
    add('Chave Anthropic presente (nao validada remotamente)',bool(cfg.get('ANTHROPIC_API_KEY')))
    add('Limites de orcamento, turnos e estoque validos',limits(cfg))
    if importlib.util.find_spec('claude_agent_sdk'):
        try:
            from claude_agent_sdk import ClaudeAgentOptions
            add('SDK suporta limite de orcamento','max_budget_usd' in ClaudeAgentOptions.__dataclass_fields__)
        except Exception: add('SDK importavel',False)
    enabled=str(cfg.get('TELEGRAM_SEND_ENABLED','')).lower()=='true'
    chat=str(cfg.get('TELEGRAM_CHAT_ID') or '').strip()
    add('Telegram configurado quando habilitado',not enabled or (bool(cfg.get('TELEGRAM_BOT_TOKEN')) and chat.isdecimal() and int(chat)>0))
    add('Credenciais do portal explicitas',bool(cfg.get('PORTAL_USER') and cfg.get('PORTAL_PASSWORD')),False)
    path=Path(cfg.get('DEMO_DOWNLOAD_DIR') or Path.home()/'Downloads'/'EproAgentDemo').expanduser()
    try:
        parent=next(p for p in (path,*path.parents) if p.exists())
        add('Pasta autorizada: ancestral existente e gravavel',parent.is_dir() and os.access(parent,os.W_OK))
    except Exception: add('Pasta autorizada',False)
    if startup:
        for port in (8000,8002): add(f'Porta {port} livre',port_free(port))
    if live:
        add('Portal local responde',local_probe(8000,'/login'))
        add('Mission Control responde',local_probe(8002,'/api/config'))
    if browser:
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as p:
                opts={'headless':True,'timeout':60000}
                if os.getenv('EPRO_BROWSER_EXECUTABLE'): opts['executable_path']=os.environ['EPRO_BROWSER_EXECUTABLE']
                elif os.getenv('EPRO_BROWSER_CHANNEL'): opts['channel']=os.environ['EPRO_BROWSER_CHANNEL']
                b=p.chromium.launch(**opts)
                try:
                    page=b.new_page(); page.set_content('<h1>QA</h1>'); add('Chromium renderiza pagina local',page.locator('h1').inner_text()=='QA')
                finally: b.close()
        except Exception: add('Chromium renderiza pagina local',False)
    if telegram:
        try:
            from dotenv import load_dotenv
            load_dotenv(ROOT/'.env')
            from telegram import check_connection
            add('Telegram getMe/getChat (somente leitura)',check_connection().get('ok') is True)
        except Exception: add('Telegram getMe/getChat (somente leitura)',False)
    return rows

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for flag in ('browser','live','startup','telegram'): p.add_argument('--'+flag,action='store_true')
    args=p.parse_args(); rows=inspect(**vars(args))
    for r in rows: print(f"[{r['status']}] {r['check']}")
    print('Preflight:', 'FAIL' if any(r['status']=='FAIL' for r in rows) else 'OK')
    sys.exit(int(any(r['status']=='FAIL' for r in rows)))
