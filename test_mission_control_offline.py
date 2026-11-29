"""Offline tests: the worker is replaced by a local fake; no external API calls."""
import json
import os
import tempfile
import unittest
import threading
import time
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
import mission_control as mc


class MissionControlTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dbpatch=patch.object(mc,'DB',Path(self.tmp.name)/'test.sqlite3')
        self.dbpatch.start(); self.addCleanup(self.dbpatch.stop)
        self.env=patch.dict(os.environ, {'ANTHROPIC_API_KEY':'secret-test-key', 'TELEGRAM_SEND_ENABLED':'true', 'TELEGRAM_BOT_TOKEN':'secret-test-bot-token', 'TELEGRAM_CHAT_ID':'123456789'})
        self.env.start(); self.addCleanup(self.env.stop)
        mc.ACTIVE=None
        self.client=TestClient(mc.app,base_url='http://127.0.0.1:8002')
        self.client.__enter__(); self.addCleanup(self.client.__exit__,None,None,None)
        self.headers={'Origin':'http://127.0.0.1:8002','X-Mission-Token':mc.TOKEN}

    def test_local_and_csrf(self):
        self.assertEqual(self.client.get('/').status_code,200)
        self.assertEqual(self.client.get('/',headers={'host':'evil.example'}).status_code,403)
        self.assertEqual(self.client.post('/api/missions',json={'prompt':'teste'}).status_code,403)
        self.assertEqual(self.client.post('/api/missions',json={'prompt':'teste'},headers={**self.headers,'Origin':'https://evil.example'}).status_code,403)

    def test_config_no_secrets(self):
        response=self.client.get('/api/config')
        self.assertTrue(response.json()['telegram_configured'])
        self.assertNotIn('secret-test',response.text)
        self.assertNotIn('123456789',response.text)

    def test_worker_lifecycle_and_single_mission(self):
        entered=threading.Event(); release=threading.Event(); done=threading.Event()
        def fake(item,prompt,authorized):
            self.assertFalse(authorized)
            entered.set(); release.wait(3)
            try:
                mc.consume(item,{'kind':'tool','name':'analisar_entregas','failed':False,'result':{'total':6,'atrasados':2}})
                mc.consume(item,{'kind':'text','text':'secret-test-key'})
                mc.consume(item,{'kind':'result','cost':0.04,'is_error':False})
                mc.finish(item,0)
            finally:
                with mc.LOCK: mc.ACTIVE=None
                done.set()
        with patch.object(mc,'run_worker',fake):
            r=self.client.post('/api/missions',headers=self.headers,json={'prompt':'teste','authorized':False})
            self.assertEqual(r.status_code,202)
            mid=r.json()['id']
            try:
                self.assertTrue(entered.wait(2))
                self.assertEqual(self.client.post('/api/missions',headers=self.headers,json={'prompt':'teste 2'}).status_code,409)
            finally:
                release.set(); self.assertTrue(done.wait(3))
            item=self.client.get('/api/missions/'+mid).json()
            self.assertEqual(item['state'],'finished')
            self.assertEqual(item['cost'],0.04)
            self.assertEqual(item['events'][1]['text'],'[REDACTED]')
            self.assertEqual(len(self.client.get('/api/missions').json()),1)
            self.assertEqual(self.client.get('/api/missions/'+mid+'/pdf/secret.pdf').status_code,404)

    def test_real_subprocess_transport_offline(self):
        root=Path(self.tmp.name)
        fake=root/'mission_worker.py'
        fake.write_text("import json,sys\nr=json.loads(sys.stdin.readline())\nassert r['authorized'] is True\nassert r['prompt'] == 'missao de teste'\nprint('EPRO_EVENT '+json.dumps({'kind':'tool','name':'listar_pdfs','failed':False,'result':['teste.pdf']}),flush=True)\nprint('EPRO_EVENT '+json.dumps({'kind':'result','cost':0.04,'is_error':False}),flush=True)\n",encoding='utf-8')
        item={'id':'transport','created':mc.now(),'state':'running','events':[]}
        with patch.object(mc,'ROOT',root):
            mc.run_worker(item,'missao de teste',True)
        stored=mc.get('transport')
        self.assertEqual(stored['state'],'finished')
        self.assertEqual(stored['cost'],0.04)
        self.assertEqual(stored['events'][0]['result'],['teste.pdf'])

    def test_failed_and_attention_states(self):
        for events,code,expected in [([{'kind':'result','is_error':True}],0,'failed'),([],0,'failed'),([{'kind':'tool','failed':True},{'kind':'result','is_error':False}],0,'attention')]:
            item={'id':'abc','created':mc.now(),'state':'running','events':events}
            mc.finish(item,code)
            self.assertEqual(mc.get('abc')['state'],expected)

    def test_restart_marks_interrupted(self):
        mc.save({'id':'stale','created':mc.now(),'state':'running','events':[]})
        mc.init_db()
        self.assertEqual(mc.get('stale')['state'],'interrupted')

    def test_send_disabled_and_invalid_input(self):
        with patch.dict(os.environ,{'TELEGRAM_SEND_ENABLED':'false'}):
            self.assertEqual(self.client.post('/api/missions',headers=self.headers,json={'prompt':'teste','authorized':True}).status_code,400)
        self.assertEqual(self.client.post('/api/missions',headers=self.headers,json={'prompt':'  '}).status_code,422)
        self.assertEqual(self.client.post('/api/missions',headers=self.headers,json={'prompt':'teste','authorized':'true'}).status_code,422)

if __name__=='__main__':unittest.main()
