from flask import Flask, jsonify, request
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import update
from datetime import datetime, timezone
import os

app=Flask(__name__); CORS(app)
app.config['SQLALCHEMY_DATABASE_URI']=os.getenv('DATABASE_URL','sqlite:///pki.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS']=False
db=SQLAlchemy(app)

class Approval(db.Model):
    id=db.Column(db.Integer,primary_key=True); title=db.Column(db.String(120)); common_name=db.Column(db.String(160)); requester=db.Column(db.String(80)); environment=db.Column(db.String(40)); cert_type=db.Column(db.String(60)); status=db.Column(db.String(30),default='PENDING'); created_at=db.Column(db.DateTime,default=lambda:datetime.now(timezone.utc))
class Audit(db.Model):
    id=db.Column(db.Integer,primary_key=True); event=db.Column(db.String(80)); detail=db.Column(db.String(240)); created_at=db.Column(db.DateTime,default=lambda:datetime.now(timezone.utc))

def seed():
    db.create_all()
    if not Approval.query.first():
        db.session.add(Approval(title='Certificate Signing Request',common_name='api.payment.internal',requester='requester',environment='Production',cert_type='TLS Server'))
        db.session.commit()

@app.get('/api/health')
def health(): return jsonify(status='ok',database='online',hsm='online',jobs='healthy')
@app.get('/api/approvals')
def approvals():
    return jsonify([{'id':a.id,'title':a.title,'commonName':a.common_name,'requester':a.requester,'environment':a.environment,'type':a.cert_type,'status':a.status,'date':a.created_at.replace(tzinfo=timezone.utc).isoformat()} for a in Approval.query.order_by(Approval.id.desc()).all()])
@app.post('/api/approvals/<int:i>/<action>')
def decision(i, action):
    outcomes = {'approve': 'APPROVED', 'reject': 'REJECTED'}
    if action not in outcomes:
        return jsonify(error='invalid action'), 400

    approval = db.get_or_404(Approval, i)
    status = outcomes[action]
    change = db.session.execute(
        update(Approval)
        .where(Approval.id == i, Approval.status == 'PENDING')
        .values(status=status)
    )
    if change.rowcount != 1:
        db.session.rollback()
        return jsonify(error='request already decided'), 409

    db.session.add(Audit(
        event='REQUEST_' + status,
        detail=f'{approval.common_name} {status.lower()} by demo reviewer',
    ))
    db.session.commit()
    return jsonify(ok=True, status=status)

@app.get('/api/search')
def search():
    q=request.args.get('q','').lower(); items=['api.payment.internal','web-app.internal','batch-service','monitoring.internal','deploy-agent','TLS Server Policy v2.0','Production HSM','Azure Key Vault (Dev)']; return jsonify([x for x in items if q in x.lower()][:8])
@app.get('/api/audit')
def audit(): return jsonify([{'event':x.event,'detail':x.detail,'time':x.created_at.isoformat()} for x in Audit.query.order_by(Audit.id.desc()).limit(30)])
if __name__=='__main__':
    with app.app_context(): seed()
    app.run(host='127.0.0.1',port=8000)
