from collections import defaultdict,deque
from datetime import datetime,timezone
from pathlib import Path
import hashlib,secrets,os
from fastapi import FastAPI,Depends,HTTPException,UploadFile,File,Request,Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse,FileResponse
from sqlalchemy.orm import Session
from sqlalchemy import select,func
from pydantic import BaseModel,EmailStr,Field
from typing import Literal
from datetime import date
from app.db import Base,engine,get_db
from app.models import Organization,User,Control,OrgControl,Assessment,Answer,AuditLog,Record
from app.core.config import settings
from app.core.security import hash_password,check_password,token_for
from app.core.deps import current_user,allow
from app.services.scoring import calculate_score

Base.metadata.create_all(bind=engine)
app=FastAPI(title="Nyasi DPDP Readiness Portal",version="1.0")
app.add_middleware(CORSMiddleware,allow_origins=[settings.frontend_origin],allow_credentials=True,allow_methods=["*"],allow_headers=["*"])
@app.middleware("http")
async def security_headers(request,call_next):
    response=await call_next(request)
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["X-Frame-Options"]="DENY"
    response.headers["Referrer-Policy"]="no-referrer"
    response.headers["Permissions-Policy"]="camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"]="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self' http://localhost:8000; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
    return response
attempts=defaultdict(deque)
def limit(request:Request,key:str):
    now=datetime.now(timezone.utc).timestamp(); q=attempts[key]
    while q and now-q[0]>60:q.popleft()
    if len(q)>=8: raise HTTPException(429,"Too many attempts; try again shortly")
    q.append(now)
def audit(db,user,action,detail=""):
    db.add(AuditLog(org_id=user.org_id,user_id=user.id,action=action,detail=detail))
def allowed_upload(filename:str,raw:bytes)->bool:
    ext=Path(filename).suffix.lower()
    if ext==".pdf":return raw.startswith(b"%PDF-")
    if ext==".png":return raw.startswith(b"\x89PNG\r\n\x1a\n")
    if ext in (".jpg",".jpeg"):return raw.startswith(b"\xff\xd8\xff")
    if ext in (".docx",".xlsx"):return raw.startswith(b"PK\x03\x04")
    if ext==".txt":
        try:raw.decode("utf-8");return b"\x00" not in raw
        except UnicodeDecodeError:return False
    return False
class Signup(BaseModel): org_name:str=Field(min_length=2,max_length=200); email:EmailStr; password:str=Field(min_length=10,max_length=128)
class Login(BaseModel): email:EmailStr; password:str
class AssessmentIn(BaseModel): title:str=Field(min_length=2,max_length=200)
class AnswerIn(BaseModel): maturity:int|None=Field(default=None,ge=0,le=4); note:str=""; na:bool=False; owner_id:int|None=None
class RecordIn(BaseModel): kind:str; data:dict
class UserIn(BaseModel): email:EmailStr; password:str=Field(min_length=10); role:str
class TaskData(BaseModel): title:str=Field(min_length=2,max_length=200); status:Literal["Open","In Progress","Done"]="Open"; priority:Literal["Low","Medium","High"]="Medium"; owner_id:int|None=None; due_date:date|None=None; comments:str=""
class RopaData(BaseModel): activity:str=Field(min_length=2,max_length=200); purpose:str=""; personal_data_categories:str=""; data_principal_categories:str=""; retention_period:str=""; processor_details:str=""; cross_border_transfer:str=""
class RiskData(BaseModel): description:str=Field(min_length=2,max_length=2000); likelihood:int=Field(ge=1,le=5); impact:int=Field(ge=1,le=5); rating:int|None=None; treatment_action:str=""; owner_id:int|None=None; status:Literal["Open","In Progress","Accepted","Closed"]="Open"
class RequestData(BaseModel): type:Literal["access","correction","erasure","grievance","nomination"]; received_date:date; handler_id:int|None=None; status:Literal["Open","In Progress","Resolved","Closed"]="Open"; correspondence_notes:str=""; resolution:str=""
class BreachData(BaseModel): facts:str=Field(min_length=2,max_length=5000); severity:Literal["Unassessed","Low","Medium","High","Critical"]="Unassessed"; timeline:list[dict]=Field(default_factory=list); containment_actions:str=""; review_notes:str=""; draft_notification:str=""
class OrgIn(BaseModel): name:str=Field(min_length=2,max_length=200)

@app.exception_handler(Exception)
async def safe_error(request,exc):
    from fastapi.responses import JSONResponse
    return JSONResponse(status_code=500,content={"error":"internal_error","message":"An unexpected error occurred"})
@app.get("/api/v1/health")
def health():return {"status":"ok"}
@app.post("/api/v1/auth/signup")
def signup(body:Signup,request:Request,db:Session=Depends(get_db)):
    limit(request,"signup:"+ (request.client.host if request.client else "unknown"))
    checks=sum((any(ch.islower() for ch in body.password),any(ch.isupper() for ch in body.password),any(ch.isdigit() for ch in body.password),any(not ch.isalnum() for ch in body.password)))
    if len(set(body.password))<6 or checks<3:raise HTTPException(400,"Choose a stronger password with mixed character types")
    if db.scalar(select(User).where(func.lower(User.email)==body.email.lower())):raise HTTPException(409,"Email already registered")
    org=Organization(name=body.org_name);db.add(org);db.flush(); user=User(org_id=org.id,email=body.email.lower(),password_hash=hash_password(body.password),role="Administrator");db.add(user);db.flush();audit(db,user,"signup","Organization created");db.commit()
    return {"access_token":token_for(user.id,org.id,user.role),"token_type":"bearer","user":{"id":user.id,"email":user.email,"role":user.role,"org_id":org.id}}
@app.post("/api/v1/auth/login")
def login(body:Login,request:Request,db:Session=Depends(get_db)):
    limit(request,"login:"+(request.client.host if request.client else "unknown"));user=db.scalar(select(User).where(func.lower(User.email)==body.email.lower()))
    if not user or not user.active or not check_password(body.password,user.password_hash):raise HTTPException(401,"Invalid email or password")
    audit(db,user,"login");db.commit();return {"access_token":token_for(user.id,user.org_id,user.role),"token_type":"bearer","user":{"id":user.id,"email":user.email,"role":user.role,"org_id":user.org_id}}
@app.get("/api/v1/me")
def me(u=Depends(current_user)):return {"id":u.id,"email":u.email,"role":u.role,"org_id":u.org_id}
@app.get("/api/v1/organization")
def get_organization(db:Session=Depends(get_db),u=Depends(allow("Administrator"))):
    org=db.get(Organization,u.org_id);return {"id":org.id,"name":org.name,"created_at":org.created_at.isoformat()}
@app.put("/api/v1/organization")
def update_organization(body:OrgIn,db:Session=Depends(get_db),u=Depends(allow("Administrator"))):
    org=db.get(Organization,u.org_id);org.name=body.name;audit(db,u,"organization.update",body.name);db.commit();return {"id":org.id,"name":org.name}
@app.get("/api/v1/controls")
def controls(db:Session=Depends(get_db),u=Depends(current_user)):
    rows=db.execute(select(Control,OrgControl).outerjoin(OrgControl,(OrgControl.control_id==Control.id)&(OrgControl.org_id==u.org_id)).where(Control.active.is_(True))).all()
    return [{"id":c.id,"code":c.code,"domain":c.domain,"title":c.title,"description":c.description,"guidance":c.guidance,"weight":o.weight if o else c.weight,"active":o.active if o else True} for c,o in rows if o is None or o.active]
@app.put("/api/v1/controls/{control_id}")
def configure_control(control_id:int,active:bool,weight:float=1,db:Session=Depends(get_db),u=Depends(allow("Administrator"))):
    if weight<=0 or weight>100:raise HTTPException(422,"Weight must be between 0 and 100")
    c=db.get(Control,control_id)
    if not c:raise HTTPException(404,"Not found")
    item=db.scalar(select(OrgControl).where(OrgControl.org_id==u.org_id,OrgControl.control_id==control_id))
    if not item:item=OrgControl(org_id=u.org_id,control_id=control_id);db.add(item)
    item.active=active;item.weight=weight;audit(db,u,"catalogue.configure",c.code);db.commit();return {"control_id":control_id,"active":active,"weight":weight}
@app.post("/api/v1/assessments")
def create_assessment(body:AssessmentIn,db:Session=Depends(get_db),u=Depends(allow("Administrator","DPO"))):
    a=Assessment(org_id=u.org_id,title=body.title);db.add(a);db.flush()
    rows=db.execute(select(Control,OrgControl).outerjoin(OrgControl,(OrgControl.control_id==Control.id)&(OrgControl.org_id==u.org_id)).where(Control.active.is_(True))).all()
    for c,o in rows:
        if o is None or o.active:db.add(Answer(assessment_id=a.id,control_id=c.id))
    audit(db,u,"assessment.create",body.title);db.commit();return {"id":a.id,"title":a.title,"status":a.status}
def get_assessment(id,db,u):
    a=db.scalar(select(Assessment).where(Assessment.id==id,Assessment.org_id==u.org_id))
    if not a:raise HTTPException(404,"Not found")
    return a
@app.get("/api/v1/assessments")
def list_assessments(db:Session=Depends(get_db),u=Depends(current_user)):
    return [{"id":a.id,"title":a.title,"status":a.status,"score":a.score,"created_at":a.created_at.isoformat()} for a in db.scalars(select(Assessment).where(Assessment.org_id==u.org_id)).all()]
@app.get("/api/v1/assessments/{id}")
def assessment_detail(id:int,db:Session=Depends(get_db),u=Depends(current_user)):
    a=get_assessment(id,db,u); rows=db.execute(select(Answer,Control).join(Control,Answer.control_id==Control.id).where(Answer.assessment_id==id)).all()
    if u.role=="Control Owner":rows=[(ans,c) for ans,c in rows if ans.owner_id==u.id]
    return {"id":a.id,"title":a.title,"status":a.status,"score":a.score,"snapshot":a.snapshot,"answers":[{"control_id":x.control_id,"code":c.code,"domain":c.domain,"title":c.title,"guidance":c.guidance,"weight":c.weight,"maturity":x.maturity,"note":x.note,"na":x.na,"owner_id":x.owner_id} for x,c in rows]}
@app.put("/api/v1/assessments/{id}/answers/{control_id}")
def save_answer(id:int,control_id:int,body:AnswerIn,db:Session=Depends(get_db),u=Depends(current_user)):
    a=get_assessment(id,db,u)
    if a.status not in ("Draft","Returned"):raise HTTPException(409,"Assessment is not editable")
    if u.role not in ("Administrator","DPO","Control Owner"):raise HTTPException(403,"Insufficient permissions")
    ans=db.scalar(select(Answer).where(Answer.assessment_id==id,Answer.control_id==control_id))
    if not ans:raise HTTPException(404,"Not found")
    if u.role=="Control Owner" and ans.owner_id!=u.id:raise HTTPException(404,"Not found")
    ans.maturity=body.maturity;ans.note=body.note;ans.na=body.na
    if body.owner_id is not None:
        if u.role not in ("Administrator","DPO"):raise HTTPException(403,"Insufficient permissions")
        owner=db.scalar(select(User).where(User.id==body.owner_id,User.org_id==u.org_id,User.active.is_(True)))
        if not owner:raise HTTPException(404,"Not found")
        ans.owner_id=body.owner_id
    audit(db,u,"assessment.answer",f"{id}:{control_id}");db.commit();return {"saved":True}
@app.post("/api/v1/assessments/{id}/submit")
def submit(id:int,db:Session=Depends(get_db),u=Depends(allow("Administrator","DPO"))):
    a=get_assessment(id,db,u);rows=db.execute(select(Answer,Control).join(Control,Answer.control_id==Control.id).where(Answer.assessment_id==id)).all()
    try:
        configs={x.control_id:x for x in db.scalars(select(OrgControl).where(OrgControl.org_id==u.org_id)).all()}
        snapshot=calculate_score([{"id":c.code,"domain":c.domain,"title":c.title,"guidance":c.guidance,"weight":configs[c.id].weight if c.id in configs else c.weight,"maturity":ans.maturity,"na":ans.na,"note":ans.note} for ans,c in rows if c.id not in configs or configs[c.id].active])
    except ValueError as e:raise HTTPException(400,str(e))
    a.status="Submitted";a.snapshot=snapshot;a.score=snapshot["overall"];audit(db,u,"assessment.submit",str(id));db.commit();return {"status":a.status,"snapshot":snapshot}
@app.post("/api/v1/assessments/{id}/review")
def review(id:int,decision:str,db:Session=Depends(get_db),u=Depends(allow("Administrator","DPO"))):
    a=get_assessment(id,db,u)
    if a.status!="Submitted" or decision not in ("approve","return"):raise HTTPException(400,"Invalid review decision")
    a.status="Approved" if decision=="approve" else "Returned";audit(db,u,"assessment."+decision,str(id));db.commit();return {"status":a.status}
@app.get("/api/v1/dashboard")
def dashboard(db:Session=Depends(get_db),u=Depends(current_user)):
    assessments=db.scalars(select(Assessment).where(Assessment.org_id==u.org_id).order_by(Assessment.created_at)).all(); latest=next((a for a in reversed(assessments) if a.snapshot),None)
    records=db.scalars(select(Record).where(Record.org_id==u.org_id)).all();tasks=[r for r in records if r.kind=="task"]
    return {"overall":latest.score if latest else 0,"domains":latest.snapshot.get("domains",{}) if latest and latest.snapshot else {},"assessments":[{"id":a.id,"title":a.title,"status":a.status,"score":a.score,"date":a.created_at.isoformat()} for a in assessments],"tasks":{"open":sum(r.data.get("status","Open")!="Done" for r in tasks),"done":sum(r.data.get("status")=="Done" for r in tasks)},"gaps":latest.snapshot.get("breakdown",[]) if latest and latest.snapshot else []}
def list_records(kind:str,db:Session,u):
    if kind not in ("tasks","ropa","risks","requests","breaches"):raise HTTPException(404,"Not found")
    if kind!="tasks" and u.role not in ("Administrator","DPO","Auditor"):raise HTTPException(403,"Insufficient permissions")
    singular={"tasks":"task","ropa":"ropa","risks":"risk","requests":"request","breaches":"breach"}[kind]
    query=select(Record).where(Record.org_id==u.org_id,Record.kind==singular)
    if kind=="tasks" and u.role=="Control Owner":query=query.where(Record.data["owner_id"].as_integer()==u.id)
    return [{"id":r.id,**r.data} for r in db.scalars(query).all()]
def create_record(kind:str,body:RecordIn,db:Session,u):
    valid={"tasks":"task","ropa":"ropa","risks":"risk","requests":"request","breaches":"breach"}
    if body.kind!=valid.get(kind):raise HTTPException(400,"Invalid record kind")
    model={"task":TaskData,"ropa":RopaData,"risk":RiskData,"request":RequestData,"breach":BreachData}[body.kind]
    try:data=model.model_validate(body.data).model_dump(mode="json")
    except Exception as exc:raise HTTPException(422,"Invalid record fields") from exc
    if body.kind=="task" and data["owner_id"] is not None and not db.scalar(select(User).where(User.id==data["owner_id"],User.org_id==u.org_id,User.active.is_(True))):raise HTTPException(404,"Not found")
    if body.kind=="risk":data["rating"]=data["likelihood"]*data["impact"]
    if body.kind=="request" and data["handler_id"] is not None and not db.scalar(select(User).where(User.id==data["handler_id"],User.org_id==u.org_id,User.active.is_(True))):raise HTTPException(404,"Not found")
    r=Record(org_id=u.org_id,kind=body.kind,data=data);db.add(r);db.flush();audit(db,u,body.kind+".create",str(r.id));db.commit();return {"id":r.id,**r.data}
def record_list_handler(kind):
    def endpoint(db:Session=Depends(get_db),u=Depends(current_user)):return list_records(kind,db,u)
    return endpoint
def record_create_handler(kind):
    def endpoint(body:RecordIn,db:Session=Depends(get_db),u=Depends(allow("Administrator","DPO"))):return create_record(kind,body,db,u)
    return endpoint
for _kind in ("tasks","ropa","risks","requests","breaches"):
    app.add_api_route(f"/api/v1/{_kind}",record_list_handler(_kind),methods=["GET"],name=f"list_{_kind}")
    app.add_api_route(f"/api/v1/{_kind}",record_create_handler(_kind),methods=["POST"],name=f"create_{_kind}")
@app.put("/api/v1/records/{id}")
def update_record(id:int,body:RecordIn,db:Session=Depends(get_db),u=Depends(current_user)):
    r=db.scalar(select(Record).where(Record.id==id,Record.org_id==u.org_id))
    if not r:raise HTTPException(404,"Not found")
    if r.kind!=body.kind:raise HTTPException(400,"Record kind cannot be changed")
    if u.role not in ("Administrator","DPO") and not (u.role=="Control Owner" and r.kind=="task" and r.data.get("owner_id")==u.id):raise HTTPException(403,"Insufficient permissions")
    if u.role=="Control Owner":
        if r.kind!="task" or r.data.get("owner_id")!=u.id or not set(body.data).issubset({"status","comments","owner_id"}):raise HTTPException(403,"Control Owners may update task status and comments only")
        data={**r.data,**body.data}
    else:data=body.data
    model={"task":TaskData,"ropa":RopaData,"risk":RiskData,"request":RequestData,"breach":BreachData}.get(r.kind)
    if model:
        try:data=model.model_validate(data).model_dump(mode="json")
        except Exception as exc:raise HTTPException(422,"Invalid record fields") from exc
    if r.kind=="risk":data["rating"]=data["likelihood"]*data["impact"]
    if r.kind=="task" and data.get("owner_id") is not None and not db.scalar(select(User).where(User.id==data["owner_id"],User.org_id==u.org_id,User.active.is_(True))):raise HTTPException(404,"Not found")
    if r.kind=="request" and data.get("handler_id") is not None and not db.scalar(select(User).where(User.id==data["handler_id"],User.org_id==u.org_id,User.active.is_(True))):raise HTTPException(404,"Not found")
    r.data=data;audit(db,u,r.kind+".update",str(id));db.commit();return {"id":r.id,**r.data}
@app.delete("/api/v1/records/{id}",status_code=204)
def delete_record(id:int,db:Session=Depends(get_db),u=Depends(allow("Administrator","DPO"))):
    r=db.scalar(select(Record).where(Record.id==id,Record.org_id==u.org_id))
    if not r:raise HTTPException(404,"Not found")
    audit(db,u,r.kind+".delete",str(id));db.delete(r);db.commit()
@app.get("/api/v1/users")
def users(db:Session=Depends(get_db),u=Depends(current_user)):
    if u.role not in ("Administrator","DPO"):raise HTTPException(403,"Insufficient permissions")
    return [{"id":x.id,"email":x.email,"role":x.role,"active":x.active} for x in db.scalars(select(User).where(User.org_id==u.org_id)).all()]
@app.post("/api/v1/users")
def add_user(body:UserIn,db:Session=Depends(get_db),u=Depends(allow("Administrator"))):
    if body.role not in ("DPO","Control Owner","Auditor"):raise HTTPException(400,"Invalid role")
    if db.scalar(select(User).where(func.lower(User.email)==body.email.lower())):raise HTTPException(409,"Email already registered")
    x=User(org_id=u.org_id,email=body.email.lower(),password_hash=hash_password(body.password),role=body.role);db.add(x);audit(db,u,"user.create",body.email);db.commit();return {"id":x.id,"email":x.email,"role":x.role}
@app.put("/api/v1/users/{user_id}")
def update_user(user_id:int,active:bool|None=None,role:str|None=None,db:Session=Depends(get_db),u=Depends(allow("Administrator"))):
    target=db.scalar(select(User).where(User.id==user_id,User.org_id==u.org_id))
    if not target:raise HTTPException(404,"Not found")
    if target.id==u.id and active is False:raise HTTPException(400,"Administrators cannot deactivate their own account")
    if role is not None:
        if role not in ("DPO","Control Owner","Auditor"):raise HTTPException(400,"Invalid role")
        target.role=role
    if active is not None:target.active=active
    audit(db,u,"user.update",str(user_id));db.commit();return {"id":target.id,"email":target.email,"role":target.role,"active":target.active}
@app.get("/api/v1/audit")
def audit_log(db:Session=Depends(get_db),u=Depends(allow("Administrator","DPO","Auditor"))):
    return [{"id":a.id,"action":a.action,"detail":a.detail,"user_id":a.user_id,"created_at":a.created_at.isoformat()} for a in db.scalars(select(AuditLog).where(AuditLog.org_id==u.org_id).order_by(AuditLog.id.desc())).all()]
@app.post("/api/v1/evidence")
async def upload(file:UploadFile=File(...),task_id:int|None=Form(default=None),db:Session=Depends(get_db),u=Depends(allow("Administrator","DPO","Control Owner"))):
    task=None
    if task_id is not None:
        task=db.scalar(select(Record).where(Record.id==task_id,Record.org_id==u.org_id,Record.kind=="task"))
        if not task:raise HTTPException(404,"Not found")
        if u.role=="Control Owner" and task.data.get("owner_id")!=u.id:raise HTTPException(404,"Not found")
    raw=await file.read(10_000_001)
    if len(raw)>10_000_000:raise HTTPException(413,"File exceeds 10 MB")
    if not allowed_upload(file.filename or "",raw):raise HTTPException(400,"File type or content not allowed")
    digest=hashlib.sha256(raw).hexdigest();name=secrets.token_hex(24);directory=Path(settings.evidence_dir);directory.mkdir(parents=True,exist_ok=True);(directory/name).write_bytes(raw)
    r=Record(org_id=u.org_id,kind="evidence",data={"name":Path(file.filename or "evidence").name,"stored":name,"sha256":digest,"uploader":u.id,"size":len(raw),"task_id":task_id});db.add(r);audit(db,u,"evidence.upload",digest);db.commit();return {"id":r.id,"name":r.data["name"],"sha256":digest,"task_id":task_id}
@app.get("/api/v1/evidence")
def evidence_list(db:Session=Depends(get_db),u=Depends(current_user)):
    return [{"id":r.id,"name":r.data["name"],"sha256":r.data["sha256"],"size":r.data["size"],"task_id":r.data.get("task_id")} for r in db.scalars(select(Record).where(Record.org_id==u.org_id,Record.kind=="evidence")).all()]
@app.get("/api/v1/evidence/{id}")
def download(id:int,db:Session=Depends(get_db),u=Depends(current_user)):
    r=db.scalar(select(Record).where(Record.id==id,Record.org_id==u.org_id,Record.kind=="evidence"))
    if not r:raise HTTPException(404,"Not found")
    path=Path(settings.evidence_dir)/r.data["stored"]
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=r.data["sha256"]:raise HTTPException(409,"Evidence integrity check failed")
    return FileResponse(path,filename=r.data["name"])
@app.get("/api/v1/reports/{id}.pdf")
def report(id:int,db:Session=Depends(get_db),u=Depends(allow("Administrator","DPO","Auditor"))):
    a=get_assessment(id,db,u)
    if a.status!="Approved" or not a.snapshot:raise HTTPException(409,"Only approved assessment snapshots can be reported")
    try:
        from jinja2 import Template
        from weasyprint import HTML
        org=db.get(Organization,u.org_id)
        tasks=[r.data for r in db.scalars(select(Record).where(Record.org_id==u.org_id,Record.kind=="task")).all()]
        html=Template('''<h1>Nyasi DPDP readiness report</h1><h2>Scope</h2><p>Organisation: {{organization}} · Assessment: {{title}}</p>
        <h2>Overall score: {{score}}%</h2><h3>Domain score table</h3><table><tr><th>Domain</th><th>Earned</th><th>Maximum</th><th>Score</th></tr>{% for k,v in domains.items() %}<tr><td>{{k}}</td><td>{{v.earned}}</td><td>{{v.maximum}}</td><td>{{v.score}}%</td></tr>{% endfor %}</table>
        <h3>Control scoring breakdown</h3><table><tr><th>Control</th><th>Domain</th><th>Weight</th><th>Maturity</th><th>Earned</th><th>Maximum</th></tr>{% for c in findings %}<tr><td>{{c.id}} · {{c.title}}</td><td>{{c.domain}}</td><td>{{c.weight}}</td><td>{% if c.na %}N/A{% else %}{{c.maturity}}/4{% endif %}</td><td>{{c.earned}}</td><td>{{c.maximum}}</td></tr>{% endfor %}</table>
        <h2>Findings</h2><ul>{% for c in findings if not c.na and c.maturity <= 2 %}<li>{{c.id}} · {{c.title}}: {{c.guidance}} <strong>Suggestion, needs human review.</strong> Note: {{c.note}}</li>{% else %}<li>No low maturity controls in this snapshot.</li>{% endfor %}</ul>
        <h2>Remediation status</h2><table><tr><th>Task</th><th>Status</th><th>Priority</th><th>Due</th></tr>{% for t in tasks %}<tr><td>{{t.title}}</td><td>{{t.status}}</td><td>{{t.priority}}</td><td>{{t.due_date or '—'}}</td></tr>{% else %}<tr><td colspan="4">No remediation tasks recorded.</td></tr>{% endfor %}</table>
        <p>Decision-support tool only. Not a legal certification or legal advice.</p>''',autoescape=True).render(organization=org.name,title=a.title,score=a.score,domains=a.snapshot["domains"],findings=a.snapshot["breakdown"],tasks=tasks)
        target=Path(settings.evidence_dir)/f"report-{a.id}.pdf";target.parent.mkdir(parents=True,exist_ok=True);HTML(string=html).write_pdf(target);return FileResponse(target,filename=f"nyasi-report-{a.id}.pdf")
    except Exception:raise HTTPException(503,"PDF renderer is unavailable")
