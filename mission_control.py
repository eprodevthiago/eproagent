"""Local-only Mission Control. Real worker uses the existing EproAgent tools."""
import json
import os
import re
import secrets
import sqlite3
import subprocess
import sys
import threading
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from dotenv import dotenv_values
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, FileResponse
from pydantic import BaseModel, Field, StrictBool

ROOT = Path(__file__).resolve().parent
DB = ROOT / 'mission_control.sqlite3'
TOKEN = secrets.token_urlsafe(32)
LOCK = threading.Lock()
ACTIVE = None
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
TERMINAL = {'finished', 'attention', 'failed', 'interrupted'}


def now():
    return datetime.now(timezone.utc).isoformat()


def connect():
    return sqlite3.connect(DB, timeout=15)


def init_db():
    with closing(connect()) as con, con:
        con.execute('CREATE TABLE IF NOT EXISTS missions (id TEXT PRIMARY KEY, created TEXT, data TEXT)')
        for mid, raw in con.execute('SELECT id,data FROM missions').fetchall():
            item = json.loads(raw)
            if item['state'] not in TERMINAL:
                item['state'] = 'interrupted'
                item['ended'] = now()
                con.execute('UPDATE missions SET data=? WHERE id=?', (json.dumps(item, ensure_ascii=False), mid))


@app.on_event('startup')
def startup():
    init_db()


def save(item):
    with closing(connect()) as con, con:
        con.execute('INSERT INTO missions VALUES (?,?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data',
                    (item['id'], item['created'], json.dumps(item, ensure_ascii=False)))


def get(mid):
    with closing(connect()) as con:
        row = con.execute('SELECT data FROM missions WHERE id=?', (mid,)).fetchone()
    if not row:
        raise HTTPException(404, 'Missao nao encontrada')
    return json.loads(row[0])


def config():
    return {**dotenv_values(ROOT / '.env'), **os.environ}


def redact(value):
    if isinstance(value, dict):
        return {k: redact(v) for k, v in value.items()}
    if isinstance(value, list):
        return [redact(v) for v in value]
    if not isinstance(value, str):
        return value
    for k, v in config().items():
        if isinstance(v, str) and v and re.search(r'TOKEN|SECRET|PASSWORD|API_KEY|CHAT_ID', k, re.I):
            # Avoid corrupting normal prose for extremely short values.
            if len(v) >= 4:
                value = value.replace(v, '[REDACTED]')
    return value[:16000]


@app.middleware('http')
async def local_only(request: Request, call_next):
    if request.headers.get('host', '') not in {'127.0.0.1:8002', 'localhost:8002'}:
        from fastapi.responses import JSONResponse
        return JSONResponse({'detail':'Somente acesso local na porta 8002'}, status_code=403)
    if request.method != 'GET':
        if (request.headers.get('origin') not in {'http://127.0.0.1:8002','http://localhost:8002'}
                or not secrets.compare_digest(request.headers.get('x-mission-token',''), TOKEN)):
            from fastapi.responses import JSONResponse
            return JSONResponse({'detail':'Solicitacao nao autorizada'}, status_code=403)
    response = await call_next(request)
    response.headers['Cache-Control'] = 'no-store'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'SAMEORIGIN' if request.method == 'GET' and re.fullmatch(r'/api/missions/[^/]+/pdf/[^/]+', request.url.path) else 'DENY'
    response.headers['Referrer-Policy'] = 'no-referrer'
    return response


class Mission(BaseModel):
    prompt: str = Field(min_length=1, max_length=4000)
    authorized: StrictBool = False


def consume(item, event):
    event = redact(event)
    event['ts'] = now()
    item['events'].append(event)
    if event.get('kind') == 'result':
        item['cost'] = event.get('cost')
    save(item)


def finish(item, exit_code):
    events = item['events']
    results = [e for e in events if e.get('kind') == 'result']
    if exit_code or not results or results[-1].get('is_error') or any(e.get('kind') == 'fatal' for e in events):
        item['state'] = 'failed'
    elif any(e.get('failed') for e in events):
        item['state'] = 'attention'
    else:
        item['state'] = 'finished'
    item['ended'] = now()
    tool_events=[e for e in events if e.get('kind')=='tool']
    item['outcome']={'operacoes':len(tool_events),'ressalvas':sum(bool(e.get('failed')) for e in tool_events),'documentos':[e['result']['arquivo'] for e in tool_events if not e.get('failed') and e.get('name') in {'baixar_relatorio','gerar_relatorio_gerencial'} and isinstance(e.get('result'),dict) and 'arquivo' in e['result']], 'envio':next((e.get('result',{}).get('status') for e in reversed(tool_events) if e.get('name')=='enviar_telegram' and isinstance(e.get('result'),dict)), 'NAO_SOLICITADO_OU_NAO_EXECUTADO')}
    save(item)


def run_worker(item, prompt, authorized):
    global ACTIVE
    exit_code = 1
    proc = None
    try:
        env = {**os.environ, 'PYTHONUTF8':'1', 'PYTHONIOENCODING':'utf-8', 'PYTHONUNBUFFERED':'1'}
        proc = subprocess.Popen([sys.executable, '-u', str(ROOT/'mission_worker.py')], cwd=ROOT, env=env,
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, encoding='utf-8', errors='replace')
        proc.stdin.write(json.dumps({'prompt': prompt, 'authorized': authorized}, ensure_ascii=True)+'\n')
        proc.stdin.close()
        with proc.stdout:
            for line in proc.stdout:
                if not line.startswith('EPRO_EVENT '):
                    continue
                try:
                    event = json.loads(line[len('EPRO_EVENT '):])
                    if isinstance(event, dict) and event.get('kind') in {'config','tool_start','tool','text','result','fatal'}:
                        consume(item,event)
                except (ValueError, TypeError):
                    continue
        exit_code = proc.wait()
    except Exception as exc:
        consume(item, {'kind':'fatal','error':type(exc).__name__, 'text':'Falha no processo local. Verifique o Telegram antes de repetir um envio.'})
        if proc is not None:
            # Do not release single-mission lock while a previous worker is active.
            proc.wait()
    finally:
        try:
            finish(item,exit_code)
        finally:
            with LOCK:
                ACTIVE = None


@app.get('/', response_class=HTMLResponse)
def home():
    return (ROOT/'mission_control.html').read_text(encoding='utf-8').replace('__MISSION_TOKEN__',TOKEN)


@app.get('/api/config')
def settings():
    cfg=config()
    return {'telegram_enabled':str(cfg.get('TELEGRAM_SEND_ENABLED','')).lower()=='true',
            'telegram_configured':bool(cfg.get('TELEGRAM_BOT_TOKEN') and cfg.get('TELEGRAM_CHAT_ID')),
            'anthropic_configured':bool(cfg.get('ANTHROPIC_API_KEY')),
            'budget':cfg.get('EPRO_AGENT_MAX_BUDGET_USD','0.50'), 'turns':cfg.get('EPRO_AGENT_MAX_TURNS','12'), 'stock_threshold':cfg.get('EPRO_STOCK_CRITICAL_THRESHOLD','5')}


@app.get('/api/missions')
def history():
    with closing(connect()) as con:
        rows=con.execute('SELECT data FROM missions ORDER BY created DESC LIMIT 100').fetchall()
    return [{k:m.get(k) for k in ('id','prompt','created','state','cost','authorized')} for m in (json.loads(r[0]) for r in rows)]


@app.get('/api/missions/{mid}')
def detail(mid: str):
    return get(mid)


@app.post('/api/missions', status_code=202)
def launch(body: Mission):
    global ACTIVE
    prompt=body.prompt.strip()
    if not prompt:
        raise HTTPException(422,'Missao vazia')
    cfg=settings()
    if not cfg['anthropic_configured']:
        raise HTTPException(400,'Configure ANTHROPIC_API_KEY no .env')
    if body.authorized and not (cfg['telegram_enabled'] and cfg['telegram_configured']):
        raise HTTPException(400,'Telegram nao habilitado ou configurado')
    with LOCK:
        if ACTIVE is not None:
            raise HTTPException(409,'Ja existe uma missao em execucao')
        item={'id':uuid4().hex, 'prompt':redact(prompt), 'created':now(), 'ended':None, 'state':'running',
              'authorized':body.authorized, 'cost':None, 'events':[]}
        save(item)
        ACTIVE=item['id']
        try:
            threading.Thread(target=run_worker, args=(item,prompt,body.authorized), daemon=True).start()
        except Exception:
            ACTIVE=None
            item['state']='failed'; save(item)
            raise
    return {'id':item['id']}


@app.get('/api/missions/{mid}/pdf/{filename}')
def pdf(mid: str, filename: str):
    item=get(mid)
    names={e.get('result',{}).get('arquivo') for e in item['events'] if e.get('kind')=='tool'
           and isinstance(e.get('result'),dict) and not e.get('failed') and e.get('name') in {'baixar_relatorio','gerar_relatorio_gerencial','validar_pdf'}}
    if filename not in names:
        raise HTTPException(404,'Documento nao registrado nesta missao')
    from operations import checked_pdf
    import hashlib
    try:
        path=checked_pdf(filename)
        expected=next(e['result']['sha256'] for e in item['events'] if e.get('name') in {'baixar_relatorio','gerar_relatorio_gerencial','validar_pdf'} and isinstance(e.get('result'),dict) and e['result'].get('arquivo')==filename and not e.get('failed'))
        if hashlib.sha256(path.read_bytes()).hexdigest()!=expected:
            raise ValueError('hash')
    except Exception:
        raise HTTPException(404,'Documento ausente, invalido ou alterado')
    return FileResponse(path, media_type='application/pdf', filename=filename, content_disposition_type='inline')


@app.post('/api/telegram/check')
def telegram_check():
    # Identical working directory, interpreter and inherited environment as the mission worker.
    # Never return child stderr or raw exception strings.
    try:
        env = {**os.environ, 'PYTHONUTF8':'1', 'PYTHONIOENCODING':'utf-8', 'PYTHONUNBUFFERED':'1'}
        proc = subprocess.run([sys.executable, '-u', str(ROOT/'diagnostico_telegram.py')],
                              cwd=ROOT, env=env, capture_output=True, text=True,
                              encoding='utf-8', errors='replace', timeout=175)
        for line in reversed(proc.stdout.splitlines()):
            if line.startswith('EPRO_DIAG '):
                data=json.loads(line[len('EPRO_DIAG '):])
                if isinstance(data,dict): return redact(data)
    except subprocess.TimeoutExpired:
        return {'ok':False,'diagnostico':'TIMEOUT_PROCESSO'}
    except Exception:
        pass
    return {'ok':False,'diagnostico':'FALHA_PROCESSO_LOCAL'}
