"""HR leave + AMS prototype; local deployment only until hardened and tested."""
import os, sqlite3, secrets
from datetime import date, datetime
from functools import wraps
from flask import Flask, g, request, render_template, redirect, url_for, abort, session, flash
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from domain import now, deadline, sla_state, transition, TICKET, CHANGE, LEAVE, SLA_HOURS
SCHEMA='''
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, password TEXT NOT NULL, role TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS leaves(id INTEGER PRIMARY KEY, owner INTEGER NOT NULL REFERENCES users(id), start TEXT NOT NULL, end TEXT NOT NULL, reason TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'PENDING');
CREATE TABLE IF NOT EXISTS tickets(id INTEGER PRIMARY KEY, owner INTEGER NOT NULL REFERENCES users(id), title TEXT NOT NULL, description TEXT NOT NULL, kind TEXT NOT NULL, priority TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'OPEN', assigned INTEGER REFERENCES users(id), created TEXT NOT NULL, due TEXT NOT NULL, resolved TEXT, rca TEXT, feedback TEXT);
CREATE TABLE IF NOT EXISTS changes(id INTEGER PRIMARY KEY, ticket INTEGER NOT NULL REFERENCES tickets(id), title TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'REQUESTED', test_result TEXT, test_notes TEXT, version TEXT UNIQUE, release_notes TEXT);
CREATE TABLE IF NOT EXISTS knowledge(id INTEGER PRIMARY KEY, title TEXT NOT NULL, body TEXT NOT NULL, ticket INTEGER REFERENCES tickets(id));
CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY, actor INTEGER REFERENCES users(id), entity TEXT NOT NULL, ref INTEGER NOT NULL, action TEXT NOT NULL, at TEXT NOT NULL);
'''
class User(UserMixin):
    def __init__(self,r): self.id=r['id'];self.username=r['username'];self.role=r['role'];self.password=r['password']
def create_app(config=None):
    app=Flask(__name__); app.config.update(SECRET_KEY=os.getenv('AMS_SECRET_KEY') or secrets.token_hex(32),DATABASE=os.getenv('AMS_DATABASE','ams.db'),SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Lax',SESSION_COOKIE_SECURE=os.getenv('AMS_HTTPS')=='1',MAX_CONTENT_LENGTH=128*1024)
    if config: app.config.update(config)
    lm=LoginManager(app);lm.login_view='login'
    def db():
        if 'db' not in g:
            g.db=sqlite3.connect(app.config['DATABASE'],timeout=10);g.db.row_factory=sqlite3.Row;g.db.execute('PRAGMA foreign_keys=ON')
        return g.db
    @app.teardown_appcontext
    def close(_):
        conn=g.pop('db',None)
        if conn: conn.close()
    with app.app_context():
        db().executescript(SCHEMA)
        # Seed only accounts whose password is explicitly configured, no default passwords.
        for role in ('employee','manager','support','admin'):
            pw=os.getenv('AMS_PASSWORD_'+role.upper())
            if pw: db().execute('INSERT OR IGNORE INTO users(username,password,role) VALUES (?,?,?)',(role,generate_password_hash(pw),role))
        db().commit()
    @lm.user_loader
    def load(uid):
        r=db().execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone();return User(r) if r else None
    def roles(*allowed):
        def deco(fn):
            @wraps(fn)
            @login_required
            def wrapped(*a,**kw):
                if current_user.role not in (*allowed,'admin'): abort(403)
                return fn(*a,**kw)
            return wrapped
        return deco
    def csrf():
        if 'csrf' not in session: session['csrf']=secrets.token_urlsafe(32)
        return session['csrf']
    app.jinja_env.globals['csrf_token']=csrf
    @app.before_request
    def protect():
        if request.method=='POST' and not secrets.compare_digest(str(session.get('csrf','')),str(request.form.get('csrf','_missing'))): abort(400,'Invalid CSRF token')
    def value(key,limit=2000):
        v=request.form.get(key,'').strip()
        if not v or len(v)>limit: abort(400,'Invalid '+key)
        return v
    def record(table,rid):
        # Table names are internal constants only.
        r=db().execute('SELECT * FROM '+table+' WHERE id=?',(rid,)).fetchone()
        if not r: abort(404)
        return r
    def begin(): db().execute('BEGIN IMMEDIATE')
    def history(entity,rid,action): db().execute('INSERT INTO history(actor,entity,ref,action,at) VALUES (?,?,?,?,?)',(current_user.id,entity,rid,action,now().isoformat()))
    def done(): db().commit();return redirect(url_for('dashboard'))
    def next_state(status,action,graph):
        try:return transition(status,action,graph)
        except ValueError:abort(409,'Invalid workflow transition')
    @app.route('/login',methods=['GET','POST'])
    def login():
        if request.method=='POST':
            r=db().execute('SELECT * FROM users WHERE username=?',(request.form.get('username',''),)).fetchone()
            if r and check_password_hash(r['password'],request.form.get('password','')):
                session.clear();login_user(User(r));return redirect(url_for('dashboard'))
            flash('Invalid username or password')
        return render_template('login.html')
    @app.post('/logout')
    @login_required
    def logout(): logout_user();session.clear();return redirect(url_for('login'))
    @app.get('/')
    @login_required
    def dashboard():
        u=current_user; staff=u.role in ('support','admin'); mgr=u.role in ('manager','admin')
        leaves=db().execute('SELECT * FROM leaves'+('' if mgr else ' WHERE owner=?')+' ORDER BY id DESC',() if mgr else (u.id,)).fetchall()
        tickets=[dict(r) for r in db().execute('SELECT * FROM tickets'+('' if staff else ' WHERE owner=?')+' ORDER BY id DESC',() if staff else (u.id,))]
        for t in tickets:t['sla']=sla_state(datetime.fromisoformat(t['due']),datetime.fromisoformat(t['resolved']) if t['resolved'] else None)
        changes=db().execute('SELECT * FROM changes ORDER BY id DESC').fetchall() if staff else []
        kb=db().execute('SELECT * FROM knowledge ORDER BY id DESC').fetchall()
        agents=db().execute("SELECT id,username FROM users WHERE role IN ('support','admin')").fetchall() if staff else []
        trail=db().execute('SELECT * FROM history ORDER BY id DESC LIMIT 100').fetchall() if u.role=='admin' else []
        return render_template('dashboard.html',leaves=leaves,tickets=tickets,changes=changes,kb=kb,agents=agents,trail=trail,staff=staff,mgr=mgr,overdue=sum(t['sla'] in ('OVERDUE','BREACHED') for t in tickets))
    @app.post('/leave')
    @login_required
    def leave():
        try: start=date.fromisoformat(value('start',10));end=date.fromisoformat(value('end',10))
        except ValueError:abort(400,'Invalid date')
        if end<start:abort(400,'End before start')
        cur=db().execute('INSERT INTO leaves(owner,start,end,reason) VALUES (?,?,?,?)',(current_user.id,start.isoformat(),end.isoformat(),value('reason')));history('leave',cur.lastrowid,'CREATE');return done()
    @app.post('/leave/<int:rid>/<action>')
    @roles('manager')
    def leave_action(rid,action):
        begin();r=record('leaves',rid)
        if r['owner']==current_user.id:abort(403,'No self approval')
        db().execute('UPDATE leaves SET status=? WHERE id=?',(next_state(r['status'],action,LEAVE),rid));history('leave',rid,action);return done()
    @app.post('/ticket')
    @login_required
    def ticket():
        priority=value('priority',2);kind=value('kind',20)
        if priority not in SLA_HOURS or kind not in ('INCIDENT','REQUEST'):abort(400,'Invalid classification')
        t=now();cur=db().execute('INSERT INTO tickets(owner,title,description,kind,priority,created,due) VALUES (?,?,?,?,?,?,?)',(current_user.id,value('title',120),value('description'),kind,priority,t.isoformat(),deadline(priority,t).isoformat()));history('ticket',cur.lastrowid,'CREATE');return done()
    @app.post('/ticket/<int:rid>/<action>')
    @roles('support')
    def ticket_action(rid,action):
        begin();r=record('tickets',rid);status=next_state(r['status'],action,TICKET)
        if action=='assign':
            agent=request.form.get('assigned','');u=db().execute("SELECT id FROM users WHERE id=? AND role IN ('support','admin')",(agent,)).fetchone()
            if not u:abort(400,'Invalid support agent')
            db().execute('UPDATE tickets SET assigned=? WHERE id=?',(u['id'],rid))
        elif current_user.role!='admin' and r['assigned']!=current_user.id:abort(403,'Not assigned to you')
        if action=='resolve':db().execute('UPDATE tickets SET resolved=?,rca=? WHERE id=?',(now().isoformat(),value('rca'),rid))
        db().execute('UPDATE tickets SET status=? WHERE id=?',(status,rid));history('ticket',rid,action);return done()
    @app.post('/ticket/<int:rid>/feedback')
    @login_required
    def feedback(rid):
        begin();r=record('tickets',rid)
        if r['owner']!=current_user.id:abort(403)
        if r['status'] not in ('RESOLVED','CLOSED'):abort(409)
        db().execute('UPDATE tickets SET feedback=? WHERE id=?',(value('feedback'),rid));history('ticket',rid,'FEEDBACK');return done()
    @app.post('/change')
    @roles('support')
    def change():
        ticket_id=request.form.get('ticket',type=int);record('tickets',ticket_id);cur=db().execute('INSERT INTO changes(ticket,title) VALUES (?,?)',(ticket_id,value('title',120)));history('change',cur.lastrowid,'CREATE');return done()
    @app.post('/change/<int:rid>/<action>')
    @roles('support')
    def change_action(rid,action):
        begin();r=record('changes',rid);status=next_state(r['status'],action,CHANGE)
        if action in ('approve','release') and current_user.role!='admin':abort(403,'Admin required')
        if action=='test':
            result=value('result',8)
            if result not in ('PASS','FAIL'):abort(400)
            db().execute('UPDATE changes SET test_result=?,test_notes=? WHERE id=?',(result,value('notes'),rid))
            if result=='FAIL':status='APPROVED'
        if action=='release':
            if r['test_result']!='PASS':abort(409,'Passing regression required')
            version=value('version',40)
            if db().execute('SELECT id FROM changes WHERE version=?',(version,)).fetchone():abort(409,'Version already exists')
            db().execute('UPDATE changes SET version=?,release_notes=? WHERE id=?',(version,value('notes'),rid))
        db().execute('UPDATE changes SET status=? WHERE id=?',(status,rid));history('change',rid,action);return done()
    @app.post('/knowledge')
    @roles('support')
    def knowledge():
        # Public to authenticated employees; do not include personal/sensitive incident details.
        ticket_id=request.form.get('ticket',type=int)
        if ticket_id:record('tickets',ticket_id)
        cur=db().execute('INSERT INTO knowledge(title,body,ticket) VALUES (?,?,?)',(value('title',120),value('body'),ticket_id));history('knowledge',cur.lastrowid,'CREATE');return done()
    return app
if __name__=='__main__':create_app().run(host='127.0.0.1',port=5000)
