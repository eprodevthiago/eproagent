"""Local demonstration portal. Not production authentication."""
import os
import io
import secrets
from pathlib import Path
from datetime import date, timedelta
from fastapi import FastAPI, Form, Request, HTTPException
from fastapi.responses import RedirectResponse, StreamingResponse
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from reportlab.pdfgen import canvas
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / '.env')
app = FastAPI(title='EproLogistics Demo')
app.add_middleware(SessionMiddleware, secret_key=os.getenv('PORTAL_SESSION_SECRET') or secrets.token_hex(32), same_site='strict')
templates = Jinja2Templates(directory=str(ROOT / 'templates'))
ORDERS = [
    ('PED-1001', 'Manhuacu', 0, 'ENTREGUE'),
    ('PED-1002', 'Caratinga', -3, 'PENDENTE'),
    ('PED-1003', 'Uba', 2, 'PENDENTE'),
    ('PED-1004', 'Manhuacu', -1, 'PENDENTE'),
    ('PED-1005', 'Caratinga', 1, 'PENDENTE'),
    ('PED-1006', 'Uba', -4, 'ENTREGUE'),
]

def rows():
    return [(i, city, (date.today()+timedelta(days=delta)).isoformat(), status) for i,city,delta,status in ORDERS]

def make_pdf(kind):
    if kind not in ('entregas', 'estoque'):
        raise ValueError('Relatorio inexistente')
    buf=io.BytesIO(); pdf=canvas.Canvas(buf)
    pdf.setFont('Helvetica-Bold', 20); pdf.drawString(45,790,'EproLogistics | '+kind.title())
    pdf.setFont('Helvetica',11); pdf.drawString(45,764,'DADOS FICTICIOS - DEMONSTRACAO')
    pdf.drawString(45,745,'Data de referencia: '+date.today().isoformat())
    pdf.setFont('Helvetica-Bold',11)
    pdf.drawString(45,710,'Pedido | Unidade | Prazo | Situacao' if kind=='entregas' else 'SKU | Unidade | Quantidade')
    pdf.setFont('Helvetica',11)
    lines=[' | '.join(row) for row in rows()] if kind=='entregas' else ['SKU-001 | Manhuacu | 12','SKU-002 | Caratinga | 4']
    for i,line in enumerate(lines): pdf.drawString(45,686-i*24,line)
    pdf.save(); return buf.getvalue()

@app.get('/')
def home(request: Request):
    if not request.session.get('authenticated'): return RedirectResponse('/login',303)
    return templates.TemplateResponse(request=request,name='dashboard.html',context={'rows':rows()})

@app.get('/login')
def login_page(request: Request):
    return templates.TemplateResponse(request=request,name='login.html',context={'error':False})

@app.post('/login')
def login(request: Request, username: str=Form(...), password: str=Form(...)):
    user=os.getenv('PORTAL_USER','logistica'); pwd=os.getenv('PORTAL_PASSWORD','troque-esta-senha')
    if secrets.compare_digest(username.encode(), user.encode()) and secrets.compare_digest(password.encode(), pwd.encode()):
        request.session.clear(); request.session['authenticated']=True
        return RedirectResponse('/',303)
    return templates.TemplateResponse(request=request,name='login.html',context={'error':True},status_code=401)

@app.get('/reports/{kind}')
def report(request: Request, kind: str):
    if not request.session.get('authenticated'): raise HTTPException(401)
    if kind not in ('entregas','estoque'): raise HTTPException(404)
    return StreamingResponse(io.BytesIO(make_pdf(kind)), media_type='application/pdf',headers={'Content-Disposition':f'attachment; filename="relatorio_{kind}.pdf"'})
