"""Bounded operations for the local sandbox."""
import os
import re
import json
import hashlib
from contextlib import closing
from pathlib import Path
from datetime import date, datetime, timezone
from uuid import uuid4
import pymupdf as fitz
from dotenv import load_dotenv
from playwright.async_api import async_playwright

ROOT=Path(__file__).resolve().parent
load_dotenv(ROOT/'.env')
DOWNLOADS=Path(os.getenv('DEMO_DOWNLOAD_DIR') or (Path.home()/'Downloads'/'EproAgentDemo')).expanduser().resolve()
BASE='http://127.0.0.1:8000'
REPORTS={'entregas':'Baixar relatorio de entregas','estoque':'Baixar relatorio de estoque'}

def checked_pdf(name):
    if Path(name).name!=name or not name.lower().endswith('.pdf'): raise ValueError('Nome PDF invalido')
    path=(DOWNLOADS/name).resolve()
    if path.parent!=DOWNLOADS or not path.is_file(): raise ValueError('PDF fora da pasta autorizada ou inexistente')
    if path.stat().st_size>10_000_000: raise ValueError('Arquivo acima do limite da demo')
    with fitz.open(path) as doc:
        if not doc.is_pdf or doc.needs_pass or not doc.page_count: raise ValueError('PDF invalido')
    return path

def list_pdfs():
    DOWNLOADS.mkdir(parents=True,exist_ok=True)
    return sorted(p.name for p in DOWNLOADS.glob('*.pdf') if p.is_file() and not p.is_symlink())

def analyze_pdf(name):
    path=checked_pdf(name)
    with fitz.open(path) as doc: text='\n'.join(p.get_text() for p in doc)
    ref=re.search(r'Data de referencia: (\d{4}-\d{2}-\d{2})',text)
    found=re.findall(r'(PED-\d+)\s*\|\s*([^|\n]+)\s*\|\s*(\d{4}-\d{2}-\d{2})\s*\|\s*(ENTREGUE|PENDENTE)',text)
    if not ref or not found or len({r[0] for r in found})!=len(found): raise ValueError('Formato de relatorio de entregas nao reconhecido')
    reference=date.fromisoformat(ref[1]); delayed=[]
    for order,city,deadline,status in found:
        overdue=(reference-date.fromisoformat(deadline)).days
        if status=='PENDENTE' and overdue>0: delayed.append({'pedido':order,'unidade':city.strip(),'dias_atraso':overdue})
    return {'data_referencia':reference.isoformat(),'total':len(found),'atrasados':len(delayed),'ocorrencias':delayed,'regra':'Pendente com prazo anterior a data de referencia'}

class Browser:
    def __init__(self): self.pw=self.browser=self.context=self.page=None
    async def open(self):
        if self.page is None:
            self.pw=await async_playwright().start()
            self.browser=await self.pw.chromium.launch(headless=False,slow_mo=180)
            self.context=await self.browser.new_context(accept_downloads=True)
            async def route_handler(route):
                if route.request.url.startswith(BASE+'/'): await route.continue_()
                else: await route.abort()
            await self.context.route('**/*',route_handler)
            self.page=await self.context.new_page()
        await self.page.goto(BASE+'/login')
        return 'Portal aberto na tela de login'
    async def login(self):
        if self.page is None: raise ValueError('Abra o portal primeiro')
        await self.page.get_by_label('Usuario',exact=True).fill(os.getenv('PORTAL_USER','logistica'))
        await self.page.get_by_label('Senha',exact=True).fill(os.getenv('PORTAL_PASSWORD','troque-esta-senha'))
        await self.page.get_by_role('button',name='Entrar',exact=True).click()
        await self.page.get_by_role('heading',name='Central de logistica').wait_for(timeout=5000)
        return 'Login confirmado pelo titulo da central'
    async def inspect(self):
        if self.page is None: raise ValueError('Abra o portal primeiro')
        await self.page.get_by_role('heading',name='Central de logistica').wait_for(timeout=5000)
        return await self.page.get_by_role('link').all_text_contents()
    async def download(self,kind):
        if kind not in REPORTS or self.page is None: raise ValueError('Relatorio invalido ou portal fechado')
        DOWNLOADS.mkdir(parents=True,exist_ok=True)
        async with self.page.expect_download(timeout=10000) as info:
            await self.page.get_by_role('link',name=REPORTS[kind],exact=True).click()
        download=await info.value
        name=f'relatorio_{kind}_{uuid4().hex[:8]}.pdf'
        await download.save_as(DOWNLOADS/name)
        path=checked_pdf(name)
        return {'arquivo':name,'bytes':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
    async def close(self):
        if self.browser: await self.browser.close()
        if self.pw: await self.pw.stop()

# This starter intentionally never sends a real message.
def prepare_message(name,caption):
    path=checked_pdf(name)
    return {'status':'SIMULACAO_NAO_ENVIADO','destino':'contato_teste','arquivo':path.name,'legenda':caption[:1024],'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}

def audit(event,result):
    # Store only demonstration metadata, never credentials.
    import sqlite3
    with closing(sqlite3.connect(ROOT/'audit.sqlite3')) as con, con:
        con.execute('CREATE TABLE IF NOT EXISTS events (ts TEXT, event TEXT, result TEXT)')
        con.execute('INSERT INTO events VALUES (?,?,?)',(datetime.now(timezone.utc).isoformat(),event,json.dumps(result,ensure_ascii=False)))
    print(f'[TOOL] {event}: {json.dumps(result,ensure_ascii=False)}',flush=True)


def send_telegram(name, caption):
    """Validate against the authorized folder before transmitting."""
    from telegram import send_document
    path = checked_pdf(name)
    return send_document(path, caption)
