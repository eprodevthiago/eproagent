from fastapi.testclient import TestClient
from portal import app
import operations
import fitz

def test_portal_and_analysis(tmp_path,monkeypatch):
    monkeypatch.setenv('PORTAL_USER','demo'); monkeypatch.setenv('PORTAL_PASSWORD','test-only')
    monkeypatch.setattr(operations,'DOWNLOADS',tmp_path)
    client=TestClient(app)
    assert client.get('/reports/entregas').status_code==401
    assert client.post('/login',data={'username':'demo','password':'wrong'}).status_code==401
    assert client.post('/login',data={'username':'demo','password':'test-only'}).status_code==200
    res=client.get('/reports/entregas'); assert res.status_code==200
    assert 'attachment' in res.headers['content-disposition']
    path=tmp_path/'relatorio.pdf'; path.write_bytes(res.content)
    with fitz.open(path) as pdf: assert pdf.page_count==1
    result=operations.analyze_pdf(path.name)
    assert result['total']==6 and result['atrasados']==2
    assert operations.prepare_message(path.name,'demo')['status']=='SIMULACAO_NAO_ENVIADO'

def test_escape(tmp_path,monkeypatch):
    import pytest
    monkeypatch.setattr(operations,'DOWNLOADS',tmp_path)
    with pytest.raises(ValueError): operations.checked_pdf('../privado.pdf')
