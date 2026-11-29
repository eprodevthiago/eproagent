"""Deterministic analysis of the EproLogistics demo PDF format; no network."""
import hashlib
import os
import re
from datetime import date
from pathlib import Path
from uuid import uuid4
from io import BytesIO
from xml.sax.saxutils import escape
import pymupdf
import operations as ops


def _read(name):
    path = ops.checked_pdf(name)
    data = path.read_bytes()
    with pymupdf.open(stream=data, filetype='pdf') as doc:
        if not doc.is_pdf or doc.needs_pass or not doc.page_count or doc.is_repaired:
            raise ValueError('PDF invalido ou reparado')
        pages = doc.page_count
        text = '\n'.join(p.get_text() for p in doc)
    return {'arquivo':path.name,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),'paginas':pages,'pdf_valido':True}, text


def validate_pdf(name):
    info, text = _read(name)
    return {**info,'texto_extraivel':bool(text.strip()),'limite':'Validacao estrutural basica; nao certifica autenticidade nem exatidao do conteudo.'}


def _rows(name, kind):
    meta, text = _read(name)
    lines = [s.strip() for s in text.splitlines() if s.strip()]
    header = 'Pedido | Unidade | Prazo | Situacao' if kind == 'entregas' else 'SKU | Unidade | Quantidade'
    if len(lines) < 5 or lines[:2] != ['EproLogistics | '+kind.title(), 'DADOS FICTICIOS - DEMONSTRACAO'] or lines[3] != header:
        raise ValueError('Formato de relatorio da demo nao reconhecido')
    match = re.fullmatch(r'Data de referencia: (\d{4}-\d{2}-\d{2})',lines[2])
    if not match or len(lines)>204:
        raise ValueError('Data ou quantidade de linhas invalida')
    ref = date.fromisoformat(match[1]); rows=[]; seen=set()
    for line in lines[4:]:
        parts=[s.strip() for s in line.split('|')]
        if len(parts)!=(4 if kind=='entregas' else 3) or not re.fullmatch(r'[A-Za-z][A-Za-z .-]{0,59}',parts[1]):
            raise ValueError('Linha do relatorio invalida')
        if kind=='entregas':
            order, city, deadline, status=parts
            if not re.fullmatch(r'PED-\d{1,12}',order) or status not in ('ENTREGUE','PENDENTE') or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',deadline): raise ValueError('Pedido invalido')
            overdue=(ref-date.fromisoformat(deadline)).days
            key=order; rows.append({'pedido':order,'unidade':city,'prazo':deadline,'situacao':status,'dias_atraso':max(0,overdue) if status=='PENDENTE' else 0})
        else:
            sku, city, qty=parts
            if not re.fullmatch(r'SKU-\d{1,12}',sku) or not re.fullmatch(r'\d{1,9}',qty): raise ValueError('SKU ou quantidade invalida')
            key=(sku,city); rows.append({'sku':sku,'unidade':city,'quantidade':int(qty)})
        if key in seen: raise ValueError('Linha duplicada')
        seen.add(key)
    if not rows: raise ValueError('Relatorio vazio')
    return meta, ref.isoformat(), rows


def analyze_deliveries(name):
    meta, ref, rows = _rows(name,'entregas')
    late=[{**r,'prioridade':'ALTA' if r['dias_atraso']>=3 else 'MEDIA'} for r in rows if r['dias_atraso']>0]
    late.sort(key=lambda r:(-r['dias_atraso'],r['pedido']))
    return {**meta,'data_referencia':ref,'total':len(rows),'atrasados':len(late),'ocorrencias':late,'regra':'Pendente com prazo anterior a data de referencia; ALTA >= 3 dias, MEDIA 1-2 dias (demo).'}


def stock_threshold():
    value=int(os.getenv('EPRO_STOCK_CRITICAL_THRESHOLD','5'))
    if not 0<=value<=1000000: raise ValueError('Limite de estoque invalido')
    return value


def analyze_stock(name):
    meta, ref, rows = _rows(name,'estoque'); limit=stock_threshold()
    critical=[{**r,'prioridade':'ALTA' if r['quantidade']==0 else 'MEDIA'} for r in rows if r['quantidade']<=limit]
    critical.sort(key=lambda r:(r['quantidade'],r['sku'],r['unidade']))
    return {**meta,'data_referencia':ref,'total_itens':len(rows),'criticos':len(critical),'limite_critico':limit,'ocorrencias':critical,'regra':'Quantidade <= limite global ilustrativo; ALTA se zero, MEDIA caso contrario. Nao e estoque minimo real.','itens':rows}


def generate_report(deliveries, stock, *, expected=None):
    """Recompute from PDF sources, not model-authored totals. Require matching dates."""
    d=analyze_deliveries(deliveries); s=analyze_stock(stock)
    if d['data_referencia']!=s['data_referencia']: raise ValueError('Datas de referencia diferentes')
    if expected is not None and any(expected.get(r['arquivo'])!=r['sha256'] for r in (d,s)):
        raise ValueError('Fonte nao baixada nesta missao ou alterada')
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    styles=getSampleStyleSheet(); styles.add(ParagraphStyle(name='SmallSource',fontSize=8,leading=11,textColor=colors.HexColor('#475569')))
    styles['Title'].textColor=colors.HexColor('#102D39'); styles['Heading2'].textColor=colors.HexColor('#087E77')
    story=[]
    def p(text, style='BodyText'): story.append(Paragraph(escape(str(text)),styles[style]))
    def table(rows,widths):
        cells=[[Paragraph(escape(str(v)),styles['BodyText']) for v in row] for row in rows]
        t=Table(cells,colWidths=widths,repeatRows=1,hAlign='LEFT'); t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#DDEDEA')),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#F1F5F9')]),('VALIGN',(0,0),(-1,-1),'TOP'),('BOTTOMPADDING',(0,0),(-1,-1),8),('TOPPADDING',(0,0),(-1,-1),6)])); story.append(t); story.append(Spacer(1,10))
    p('EPROAGENT / OPERATIONAL INTELLIGENCE','Heading2'); p('Relatório gerencial consolidado','Title')
    p('DADOS FICTÍCIOS • DEMONSTRAÇÃO | Referência: '+d['data_referencia'])
    story.append(Spacer(1,10)); table([['Pedidos analisados','Atrasados','Itens SKU/unidade','Estoque crítico'],[d['total'],d['atrasados'],s['total_itens'],s['criticos']]],[118,100,125,125])
    p('1. Entregas em atraso','Heading2'); table([['Pedido','Unidade','Dias','Prioridade']]+[[r['pedido'],r['unidade'],r['dias_atraso'],r['prioridade']] for r in d['ocorrencias']] or [],[115,168,65,120])
    if not d['ocorrencias']: p('Nenhum atraso identificado.')
    p('2. Estoque crítico','Heading2'); table([['SKU','Unidade','Quantidade','Prioridade']]+[[r['sku'],r['unidade'],r['quantidade'],r['prioridade']] for r in s['ocorrencias']],[115,168,85,100])
    if not s['ocorrencias']: p('Nenhum item crítico identificado pelo critério de demonstração.')
    p('3. Recomendações operacionais','Heading2')
    if d['atrasados']: p('Revisar os pedidos atrasados com a logística, priorizando atrasos de três dias ou mais; confirmar prazo com o responsável.')
    if s['criticos']: p('Conferir saldo físico, reservas e demanda dos itens sinalizados; avaliar reposição ou transferência somente após validação humana.')
    if not d['atrasados'] and not s['criticos']: p('Manter o monitoramento periódico.')
    p('Critérios e limitações','Heading2'); p(d['regra']); p(f"Estoque crítico: quantidade menor ou igual a {s['limite_critico']}. Limite ilustrativo global, não representa o estoque mínimo da Yanmaq. Prioridade ALTA: saldo zero; MEDIA: demais críticos. Sem previsão de demanda ou decisão automática de compra.")
    p('Fontes e integridade','Heading2')
    for r in (d,s): p(r['arquivo']+' | SHA-256: '+r['sha256'][:32]+' '+r['sha256'][32:],'SmallSource')
    def footer(c,doc):
        c.setStrokeColor(colors.HexColor('#DDEDEA')); c.line(48,42,547,42); c.setFont('Helvetica',8); c.setFillColor(colors.HexColor('#475569')); c.drawString(48,28,'eprodev | EproAgent v0.4 | Ambiente demonstrativo'); c.drawRightString(547,28,str(doc.page))
    buf=BytesIO(); SimpleDocTemplate(buf,pagesize=A4,rightMargin=62,leftMargin=62,topMargin=42,bottomMargin=57).build(story,onFirstPage=footer,onLaterPages=footer)
    name='relatorio_gerencial_'+uuid4().hex[:12]+'.pdf'; ops.DOWNLOADS.mkdir(parents=True,exist_ok=True)
    with (ops.DOWNLOADS/name).open('xb') as f: f.write(buf.getvalue())
    return {**validate_pdf(name),'data_referencia':d['data_referencia'],'pedidos':d['total'],'atrasados':d['atrasados'],'itens_estoque':s['total_itens'],'criticos':s['criticos'],'limite_critico':s['limite_critico'],'fontes':[{'arquivo':r['arquivo'],'sha256':r['sha256']} for r in (d,s)]}
