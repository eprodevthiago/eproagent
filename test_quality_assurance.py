"""Exercise real local guard/worker code with a fake SDK, never real external calls."""
import asyncio
import importlib.util
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch
from fastapi.testclient import TestClient
import operations as ops
import portal
import qa_check

class QualityTests(unittest.TestCase):
    def test_path_escape(self):
        with tempfile.TemporaryDirectory() as t, patch.object(ops,'DOWNLOADS',Path(t)):
            for name in ('../secret.pdf','..\\secret.pdf','C:\\secret.pdf','missing.pdf','file.txt'):
                with self.subTest(name=name), self.assertRaises(ValueError): ops.checked_pdf(name)

    def test_corrupt_pdf(self):
        with tempfile.TemporaryDirectory() as t, patch.object(ops,'DOWNLOADS',Path(t)):
            (Path(t)/'bad.pdf').write_bytes(b'not a PDF')
            with self.assertRaises(Exception): ops.checked_pdf('bad.pdf')

    def test_portal_credentials_and_missing_report(self):
        with patch.dict(os.environ,{'PORTAL_USER':'qa','PORTAL_PASSWORD':'qa-only'}), TestClient(portal.app) as c:
            self.assertEqual(c.get('/reports/estoque').status_code,401)
            self.assertEqual(c.post('/login',data={'username':'qa','password':'incorrect'}).status_code,401)
            self.assertEqual(c.get('/reports/estoque').status_code,401)
            self.assertEqual(c.post('/login',data={'username':'qa','password':'qa-only'}).status_code,200)
            self.assertEqual(c.get('/reports/frota').status_code,404)
            self.assertEqual(c.get('/reports/estoque').status_code,200)

    def test_limits(self):
        self.assertTrue(qa_check.limits({}))
        for v in ('NaN','inf','0','-1','abc'):
            self.assertFalse(qa_check.limits({'EPRO_AGENT_MAX_BUDGET_USD':v}))
        for v in ('0','31','abc'): self.assertFalse(qa_check.limits({'EPRO_AGENT_MAX_TURNS':v}))
        self.assertFalse(qa_check.limits({'EPRO_STOCK_CRITICAL_THRESHOLD':'-1'}))

    def worker(self, authorized, calls, enabled=True, budget='0.50', turns='20', open_error=False):
        fake=types.ModuleType('claude_agent_sdk'); captured={}; outputs=[]
        class Options:
            __dataclass_fields__={'max_budget_usd':None,'strict_mcp_config':None}
            def __init__(self,**kw): captured.update(kw)
        def tool(name,desc,schema):
            def dec(fn): fn.name=name; return fn
            return dec
        class Client:
            def __init__(self,options): pass
            async def __aenter__(self): return self
            async def __aexit__(self,*a): pass
            async def query(self,prompt): pass
            async def receive_response(self):
                tools=captured['mcp_servers']['epro']
                for name,args in calls: outputs.append(await tools[name](args))
                yield types.SimpleNamespace(total_cost_usd=0.01,is_error=False)
        fake.ClaudeAgentOptions=Options;fake.ClaudeSDKClient=Client;fake.tool=tool
        fake.create_sdk_mcp_server=lambda **kw:{t.name:t for t in kw['tools']}
        fake.AssistantMessage=type('AssistantMessage',(),{});fake.TextBlock=type('TextBlock',(),{})
        spec=importlib.util.spec_from_file_location('qa_worker',Path(__file__).parent/'mission_worker.py')
        worker=importlib.util.module_from_spec(spec)
        env={'ANTHROPIC_API_KEY':'qa-fake','TELEGRAM_SEND_ENABLED':str(enabled).lower(),'EPRO_AGENT_MAX_BUDGET_USD':budget,'EPRO_AGENT_MAX_TURNS':turns}
        with patch.dict(sys.modules,{'claude_agent_sdk':fake}), patch.dict(os.environ,env):
            spec.loader.exec_module(worker)
            browser=Mock();browser.close=AsyncMock();browser.open=AsyncMock(side_effect=ConnectionError('qa-only')) if open_error else AsyncMock(return_value='ok')
            with patch.object(worker,'Browser',return_value=browser), patch.object(worker,'audit'), patch.object(worker,'emit') as emit, patch.object(worker,'send_telegram',return_value={'status':'ACEITO_PELO_TELEGRAM','message_id':1}) as send:
                asyncio.run(worker.main('QA mock',authorized))
                return outputs,send.call_count,captured,emit.call_args_list

    def test_unauthorized_send(self):
        out,count,_,_=self.worker(False,[('enviar_telegram',{'arquivo':'a.pdf','legenda':'QA'})]);self.assertEqual(count,0);self.assertTrue(out[0]['isError'])

    def test_disabled_send_even_with_authorization(self):
        out,count,_,_=self.worker(True,[('enviar_telegram',{'arquivo':'a.pdf','legenda':'QA'})],enabled=False);self.assertEqual(count,0);self.assertTrue(out[0]['isError'])

    def test_single_send_and_sdk_options(self):
        args={'arquivo':'a.pdf','legenda':'QA'}
        out,count,cfg,_=self.worker(True,[('enviar_telegram',args),('enviar_telegram',args)])
        self.assertEqual(count,1);self.assertFalse(out[0]['isError']);self.assertTrue(out[1]['isError']);self.assertEqual(cfg['max_budget_usd'],.5);self.assertEqual(cfg['max_turns'],20);self.assertEqual(cfg['tools'],[]);self.assertTrue(cfg['strict_mcp_config'])

    def test_invalid_budget_stops_before_sdk(self):
        with self.assertRaises(SystemExit): self.worker(False,[],budget='NaN')

    def test_portal_unavailable_event(self):
        out,count,_,events=self.worker(False,[('abrir_portal',{})],open_error=True)
        self.assertTrue(out[0]['isError']);self.assertEqual(count,0)
        self.assertTrue(any(c.args==('tool',) and c.kwargs.get('failed') for c in events))

if __name__=='__main__': unittest.main()
