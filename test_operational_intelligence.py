import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from datetime import date
import hashlib
import pymupdf
from reportlab.pdfgen import canvas
import operations as ops
import operational_intelligence as oi
import mission_control as mc
from fastapi.testclient import TestClient


def fixture(path, kind, rows, ref='2026-11-28'):
    c=canvas.Canvas(str(path)); c.setFont('Helvetica-Bold',20); c.drawString(45,790,'EproLogistics | '+kind.title()); c.setFont('Helvetica',11)
    c.drawString(45,764,'DADOS FICTICIOS - DEMONSTRACAO'); c.drawString(45,745,'Data de referencia: '+ref)
    c.drawString(45,710,'Pedido | Unidade | Prazo | Situacao' if kind=='entregas' else 'SKU | Unidade | Quantidade')
    for i,row in enumerate(rows): c.drawString(45,686-i*24,row)
    c.save()


class IntelligenceTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup); self.root=Path(tmp.name)
        for obj,attr,val in [(ops,'DOWNLOADS',self.root),(ops,'ROOT',self.root),(mc,'DB',self.root/'missions.sqlite3')]:
            p=patch.object(obj,attr,val); p.start(); self.addCleanup(p.stop)
        p=patch.dict(os.environ,{'EPRO_STOCK_CRITICAL_THRESHOLD':'5'});p.start();self.addCleanup(p.stop)
        self.d='entregas.pdf';self.s='estoque.pdf'
        fixture(self.root/self.d,'entregas',['PED-1001 | Manhuacu | 2026-11-28 | ENTREGUE','PED-1002 | Caratinga | 2026-11-25 | PENDENTE','PED-1003 | Uba | 2026-11-30 | PENDENTE','PED-1004 | Manhuacu | 2026-11-27 | PENDENTE','PED-1005 | Caratinga | 2026-11-29 | PENDENTE','PED-1006 | Uba | 2026-11-24 | ENTREGUE'])
        fixture(self.root/self.s,'estoque',['SKU-001 | Manhuacu | 12','SKU-002 | Caratinga | 4'])
    def test_validation(self):
        r=oi.validate_pdf(self.d); self.assertTrue(r['pdf_valido']);self.assertEqual(r['paginas'],1);self.assertEqual(r['sha256'],hashlib.sha256((self.root/self.d).read_bytes()).hexdigest())
        with self.assertRaises(ValueError): oi.validate_pdf('../entregas.pdf')
    def test_delivery(self):
        r=oi.analyze_deliveries(self.d);self.assertEqual((r['total'],r['atrasados']),(6,2));self.assertEqual([x['prioridade'] for x in r['ocorrencias']],['ALTA','MEDIA'])
    def test_stock_and_threshold(self):
        r=oi.analyze_stock(self.s);self.assertEqual((r['total_itens'],r['criticos']),(2,1));self.assertEqual(r['ocorrencias'][0]['sku'],'SKU-002')
        with patch.dict(os.environ,{'EPRO_STOCK_CRITICAL_THRESHOLD':'3'}): self.assertEqual(oi.analyze_stock(self.s)['criticos'],0)
    def test_reject_invalid_rows(self):
        fixture(self.root/self.s,'estoque',['SKU-002 | Caratinga | 4','SKU-002 | Caratinga | 4'])
        with self.assertRaises(ValueError):oi.analyze_stock(self.s)
        fixture(self.root/self.s,'estoque',['SKU-002 | Caratinga | -4'])
        with self.assertRaises(ValueError):oi.analyze_stock(self.s)
    def test_wrong_kind_and_date(self):
        with self.assertRaises(ValueError):oi.analyze_stock(self.d)
        fixture(self.root/self.s,'estoque',['SKU-002 | Caratinga | 4'],ref='2026-11-29')
        with self.assertRaises(ValueError):oi.generate_report(self.d,self.s)
    def test_source_binding(self):
        with self.assertRaises(ValueError):oi.generate_report(self.d,self.s,expected={})
        expected={n:oi.validate_pdf(n)['sha256'] for n in (self.d,self.s)}
        fixture(self.root/self.s,'estoque',['SKU-002 | Caratinga | 9'])
        with self.assertRaises(ValueError):oi.generate_report(self.d,self.s,expected=expected)
    def test_generate_and_serve(self):
        expected={n:oi.validate_pdf(n)['sha256'] for n in (self.d,self.s)}
        r=oi.generate_report(self.d,self.s,expected=expected);self.assertEqual((r['pedidos'],r['atrasados'],r['criticos']),(6,2,1));self.assertTrue(r['pdf_valido'])
        with pymupdf.open(self.root/r['arquivo']) as doc: text='\n'.join(p.get_text() for p in doc)
        self.assertIn('SKU-002',text);self.assertIn('PED-1002',text);self.assertIn('ilustrativo',text)
        with TestClient(mc.app,base_url='http://127.0.0.1:8002') as client:
            item={'id':'test','created':mc.now(),'state':'running','events':[{'kind':'tool','name':'gerar_relatorio_gerencial','result':r,'failed':False},{'kind':'result','is_error':False}]}
            mc.finish(item,0);self.assertEqual(mc.get('test')['outcome']['documentos'],[r['arquivo']]);url='/api/missions/test/pdf/'+r['arquivo'];self.assertEqual(client.get(url).status_code,200)
            (self.root/r['arquivo']).write_bytes((self.root/self.d).read_bytes());self.assertEqual(client.get(url).status_code,404)
    def test_audit_closes(self):
        ops.audit('test',{'ok':True});(self.root/'audit.sqlite3').unlink()

if __name__=='__main__':unittest.main()
