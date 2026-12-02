import pytest
pytest.importorskip('flask')
pytest.importorskip('flask_login')
from app import create_app
@pytest.fixture
def c(tmp_path,monkeypatch):
    for role in ('EMPLOYEE','ADMIN','SUPPORT','MANAGER'):monkeypatch.setenv('AMS_PASSWORD_'+role,'test-'+role)
    app=create_app({'TESTING':True,'DATABASE':str(tmp_path/'test.db'),'SECRET_KEY':'testing-only'})
    return app.test_client()
def post(c,path,data=None):
    with c.session_transaction() as s:token=s.get('csrf')
    return c.post(path,data={**(data or {}),'csrf':token})
def login(c,role):
    c.get('/login');assert post(c,'/login',{'username':role,'password':'test-'+role.upper()}).status_code==302;c.get('/')
def logout(c):assert post(c,'/logout').status_code==302
def test_ticket_release(c):
    login(c,'employee');assert post(c,'/ticket',{'title':'Leave request error','description':'Synthetic test','kind':'INCIDENT','priority':'P1'}).status_code==302
    assert post(c,'/ticket/1/assign',{'assigned':3}).status_code==403;logout(c);login(c,'admin')
    assert post(c,'/ticket/1/assign',{'assigned':3}).status_code==302
    assert post(c,'/ticket/1/start').status_code==302
    assert post(c,'/ticket/1/resolve',{'rca':'Synthetic resolution'}).status_code==302
    assert post(c,'/change',{'ticket':1,'title':'Fix leave validation'}).status_code==302
    assert post(c,'/change/1/release',{'version':'1.1.0','notes':'Test'}).status_code==409
    assert post(c,'/change/1/approve').status_code==302
    assert post(c,'/change/1/test',{'result':'FAIL','notes':'Reproduced issue'}).status_code==302
    assert post(c,'/change/1/release',{'version':'1.1.0','notes':'Test'}).status_code==409
    assert post(c,'/change/1/test',{'result':'PASS','notes':'Regression passed'}).status_code==302
    assert post(c,'/change/1/release',{'version':'1.1.0','notes':'Synthetic release'}).status_code==302
    assert b'RELEASED' in c.get('/').data
    assert c.post('/knowledge',data={'title':'X','body':'Y'}).status_code==400

def test_leave(c):
    login(c,'employee');assert post(c,'/leave',{'start':'2026-12-04','end':'2026-12-05','reason':'Personal'}).status_code==302
    assert post(c,'/leave/1/approve').status_code==403;logout(c);login(c,'manager');assert post(c,'/leave/1/approve').status_code==302;assert b'APPROVED' in c.get('/').data
