import json, pathlib, os
from playwright.sync_api import sync_playwright
html=(pathlib.Path(__file__).resolve().parent / 'mission_control.html').read_text(encoding='utf-8').replace('__MISSION_TOKEN__','offline')
mid='a'*32
start='2026-11-28T19:10:00+00:00';end='2026-11-28T19:10:48+00:00'
mission={'id':mid,'prompt':'Missao de teste offline','created':start,'ended':end,'state':'finished','cost':.083579,'events':[],'outcome':{'operacoes':12,'ressalvas':0}}
def event(name,result,failed=False):
    mission['events'].extend([{'kind':'tool_start','name':name,'ts':start},{'kind':'tool','name':name,'result':result,'failed':failed,'ts':'2026-11-28T19:10:02+00:00'}])
for n in ['abrir_portal','autenticar','inspecionar_portal']:event(n,'ok')
for n in ['entregas','estoque']:event('baixar_relatorio',{'arquivo':f'relatorio_{n}_12345678.pdf','sha256':'f'*64,'bytes':1784})
for n in ['entregas','estoque']:event('validar_pdf',{'arquivo':f'relatorio_{n}_12345678.pdf','sha256':'f'*64,'bytes':1784})
event('analisar_entregas',{'total':6,'atrasados':2,'ocorrencias':[{'pedido':'PED-1002','unidade':'Caratinga','dias_atraso':3,'prioridade':'ALTA'},{'pedido':'PED-1004','unidade':'Manhuacu','dias_atraso':1,'prioridade':'MEDIA'}]})
event('analisar_estoque',{'total_itens':2,'criticos':1,'limite_critico':5,'ocorrencias':[{'sku':'SKU-002','unidade':'Caratinga','quantidade':4,'prioridade':'MEDIA'}]})
event('gerar_relatorio_gerencial',{'arquivo':'relatorio_gerencial_123456789abc.pdf','sha256':'a'*64,'bytes':3179})
event('enviar_telegram',{'status':'ACEITO_PELO_TELEGRAM','message_id':10,'http':200})
event('consultar_auditoria',{})
mission['events'].append({'kind':'text','text':'**Relatório gerado**. <script>alert(1)</script>'})
with sync_playwright() as p:
    opts={'headless':True,'timeout':60000}
    if os.getenv('EPRO_BROWSER_EXECUTABLE'): opts['executable_path']=os.environ['EPRO_BROWSER_EXECUTABLE']
    elif os.getenv('EPRO_BROWSER_CHANNEL'): opts['channel']=os.environ['EPRO_BROWSER_CHANNEL']
    browser=p.chromium.launch(**opts)
    page=browser.new_page(viewport={'width':1440,'height':1000},accept_downloads=True)
    errors=[];page.on('pageerror',lambda e: errors.append(str(e)))
    mock={'/api/config':{'anthropic_configured':True,'telegram_enabled':True,'telegram_configured':True,'budget':'0.50','turns':'20','stock_threshold':'5'},'/api/missions':[{k:mission[k] for k in ['id','prompt','created','state','cost']}],'/api/missions/'+mid:mission}
    mock_js="<script>const mockData="+json.dumps(mock).replace("<","\\u003c")+";window.fetch=async (path)=>({ok:true,json:async()=>mockData[path]});</script>"
    page.set_content(html.replace('<script>',mock_js+'<script>',1),wait_until='domcontentloaded',timeout=12000)
    page.wait_for_function("document.querySelector('#execOps').textContent==='12 / 12'",timeout=10000)
    assert page.locator('#execLate').inner_text()=='2 / 6'
    assert page.locator('#execStock').inner_text()=='1 / 2'
    assert page.locator('#execFlow .exec-node').count()==12
    assert page.locator('#execPriority .exec-priority').count()==3
    assert page.locator('#histCount').inner_text()=='1 / 1'
    assert page.locator('#simHours').inner_text()=='33,3 h'
    page.evaluate("window.URL.createObjectURL=b=>{window.exported=b;return 'blob:offline'};HTMLAnchorElement.prototype.click=function(){window.exportName=this.download};")
    page.evaluate("document.getElementById('exportEvidence').onclick()")
    d=json.loads(page.evaluate('window.exported.text()'));assert d['operacoes']==12 and len(d['documentos'])==3 and 'prompt' not in d
    assert page.evaluate('window.exportName').endswith('.json')
    page.locator('#focus').click();assert not page.locator('.composer').is_visible()
    if os.getenv('EPRO_PREVIEW_PATH'):
        page.screenshot(path=os.environ['EPRO_PREVIEW_PATH'],full_page=True,timeout=10000)
    page.locator('#focus').click();assert page.locator('.composer').is_visible()
    page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+2')
    assert page.locator('#result script').count()==0
    assert page.evaluate("simulation(500,5,1,0.083579).hours") == 500*4/60
    assert page.evaluate("simulation(0,5,1,0.08)===null")
    assert page.evaluate("historyMetrics([{state:'finished',cost:0},{state:'failed',cost:null}]).count") == 1
    legacy=page.evaluate("evidence({state:'finished',events:[{kind:'tool',name:'enviar_telegram',failed:true,result:{status:'ENVIO_INCERTO',secret:'PRIVATE'}}]})")
    assert legacy['envio_telegram']['status']=='ENVIO_INCERTO' and legacy['linha_do_tempo'][0]['seconds'] is None
    assert 'PRIVATE' not in json.dumps(legacy) and legacy['ressalvas']==1
    assert page.evaluate("execSummary({state:'running',events:[{kind:'tool_start',name:'abrir_portal'}]}).nodes[0].status")=='running'
    assert page.evaluate("execSummary({state:'interrupted',events:[{kind:'tool_start',name:'abrir_portal'}]}).nodes[0].status")=='interrupted'
    blocked=page.evaluate("evidence({state:'attention',events:[{kind:'tool',name:'enviar_telegram',failed:true,result:{status:'NAO_AUTORIZADO'}}]})")
    assert blocked['linha_do_tempo'][0]['status']=='blocked' and blocked['ressalvas']==1
    assert blocked['envio_telegram']['status']=='NAO_AUTORIZADO'
    page.evaluate("render({id:'b'.repeat(32),created:'2026-11-28T19:10:00+00:00',ended:'2026-11-28T19:10:02+00:00',state:'attention',events:[{kind:'tool',name:'enviar_telegram',failed:true,result:{status:'NAO_AUTORIZADO'}}]})")
    assert 'BLOQUEADO' in page.locator('#events').inner_text()
    assert page.locator('#execSend').inner_text()=='Bloqueado'
    assert not errors,errors
    browser.close()
    print('Browser offline OK: rendering, 12 nodes, priorities, history, simulation, export, focus, mobile, safe Markdown')
