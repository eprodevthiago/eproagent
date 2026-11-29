import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
import requests
import telegram
import mission_control as mc
from fastapi.testclient import TestClient

class DiagnosticTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.pdf=self.root/'demo.pdf'; self.pdf.write_bytes(b'%PDF-1.4 demo')
        self.env=patch.dict(os.environ,{'TELEGRAM_SEND_ENABLED':'true','TELEGRAM_BOT_TOKEN':'sensitive-token','TELEGRAM_CHAT_ID':'123456'})
        self.env.start(); self.addCleanup(self.env.stop)

    def test_error_categories_and_no_retry(self):
        for index,(error,expected) in enumerate([(requests.ConnectTimeout('sensitive-token'),'TIMEOUT_CONEXAO'),(requests.ReadTimeout('sensitive-token'),'TIMEOUT_RESPOSTA'),(requests.ConnectionError('sensitive-token'),'CONEXAO'),(requests.exceptions.SSLError('sensitive-token'),'TLS')]):
            with self.subTest(expected=expected), patch('telegram.requests.post',side_effect=error) as post:
                ledger=self.root/f'{index}.sqlite3'
                r=telegram.send_document(self.pdf,'teste',ledger=ledger)
                self.assertEqual(r['status'],'ENVIO_INCERTO'); self.assertEqual(r['diagnostico'],expected)
                self.assertNotIn('sensitive-token',str(r))
                self.assertEqual(telegram.send_document(self.pdf,'teste',ledger=ledger)['status'],'DUPLICADO_BLOQUEADO')
                post.assert_called_once()

    def test_invalid_response_keeps_http(self):
        with patch('telegram.requests.post') as post:
            post.return_value=Mock(status_code=502); post.return_value.json.side_effect=ValueError('sensitive-token')
            result=telegram.send_document(self.pdf,'teste',ledger=self.root/'ledger.sqlite3')
            self.assertEqual(result['http'],502); self.assertEqual(result['diagnostico'],'RESPOSTA_INVALIDA')
            self.assertNotIn('sensitive-token',str(result))

    def test_read_only_probe(self):
        bot=Mock(ok=True,status_code=200); bot.json.return_value={'ok':True,'result':{'id':99}}
        chat=Mock(ok=True,status_code=200); chat.json.return_value={'ok':True,'result':{'id':123456,'type':'private'}}
        with patch('telegram.requests.get',side_effect=[bot,chat]) as get, patch('telegram.requests.post') as post:
            result=telegram.check_connection(); self.assertTrue(result['ok']); self.assertEqual(get.call_count,2); post.assert_not_called()
            self.assertNotIn('123456',str(result))

    def test_mismatched_chat(self):
        bot=Mock(ok=True,status_code=200); bot.json.return_value={'ok':True}
        chat=Mock(ok=True,status_code=200); chat.json.return_value={'ok':True,'result':{'id':111,'type':'group'}}
        with patch('telegram.requests.get',side_effect=[bot,chat]): self.assertEqual(telegram.check_connection()['diagnostico'],'CHAT_DIVERGENTE')

    def test_probe_endpoint_csrf_and_transport(self):
        with patch.object(mc,'DB',self.root/'mc.sqlite3'), TestClient(mc.app,base_url='http://127.0.0.1:8002') as client, patch('mission_control.subprocess.run') as run:
            run.return_value=Mock(stdout='EPRO_DIAG '+json.dumps({'ok':True,'diagnostico':'BOT_E_CHAT_VALIDOS'}))
            self.assertEqual(client.post('/api/telegram/check').status_code,403); run.assert_not_called()
            headers={'Origin':'http://127.0.0.1:8002','X-Mission-Token':mc.TOKEN}
            result=client.post('/api/telegram/check',headers=headers)
            self.assertEqual(result.status_code,200); self.assertTrue(result.json()['ok']); run.assert_called_once()

    def test_tool_start_is_not_completion(self):
        with patch.object(mc,'DB',self.root/'mc.sqlite3'):
            mc.init_db(); item={'id':'test','created':mc.now(),'state':'running','events':[]}
            mc.consume(item,{'kind':'tool_start','name':'enviar_telegram'})
            mc.consume(item,{'kind':'tool','name':'enviar_telegram','failed':True,'result':{'status':'ENVIO_INCERTO'}})
            mc.consume(item,{'kind':'result','is_error':False,'cost':0.04}); mc.finish(item,0)
            self.assertEqual(mc.get('test')['state'],'attention')

if __name__=='__main__': unittest.main()
