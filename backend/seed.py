from sqlalchemy import select
from app.db import Base,engine,SessionLocal
from app.models import Control,Organization,User,Assessment,Answer,Record
from app.core.security import hash_password
from app.services.scoring import calculate_score

Base.metadata.create_all(bind=engine)
items={
"Notice and Consent":["Clear notice before collection","Notice in accessible language","Purpose specific consent","Consent withdrawal mechanism","Consent records maintained"],
"Data Principal Rights":["Access request process","Correction request process","Erasure request process","Grievance handling channel","Nomination request process"],
"Security Safeguards":["Access control and least privilege","Encryption of personal data","Security logging and monitoring","Processor security review","Periodic vulnerability assessment"],
"Breach Response":["Incident detection procedure","Breach escalation and triage","Containment and recovery plan","Incident records maintained"],
"Retention and Erasure":["Retention schedule documented","Purpose based retention review","Secure deletion process","Deletion verification evidence"],
"Governance and Accountability":["Privacy roles and responsibilities","Processing inventory maintained","Privacy training delivered","Periodic compliance review"]}
with SessionLocal() as db:
  for domain,titles in items.items():
    for i,title in enumerate(titles,1):
      code=f"{list(items).index(domain)+1:02d}.{i:02d}"
      if not db.scalar(select(Control).where(Control.code==code)):db.add(Control(domain=domain,code=code,title=title,description=f"Assess whether the organisation has implemented {title.lower()}.",guidance=f"Document the current approach, accountable owner, operating evidence, and review cadence for {title.lower()}.",reference="DPDP Act 2023 (sample mapping; validate)",weight=1.0))
  if not db.scalar(select(Organization).where(Organization.name=="Nyasi Demo")):
    org=Organization(name="Nyasi Demo");db.add(org);db.flush()
    for email,role in [("admin@demo.nyasi.local","Administrator"),("dpo@demo.nyasi.local","DPO"),("owner@demo.nyasi.local","Control Owner"),("auditor@demo.nyasi.local","Auditor")]:db.add(User(org_id=org.id,email=email,password_hash=hash_password("NyasiDemo2026!"),role=role))
  org=db.scalar(select(Organization).where(Organization.name=="Nyasi Demo"))
  if not db.scalar(select(Assessment).where(Assessment.org_id==org.id)):
    controls=db.scalars(select(Control).where(Control.active.is_(True))).all();assessment=Assessment(org_id=org.id,title="Sample readiness assessment",status="Approved");db.add(assessment);db.flush();rows=[]
    for n,c in enumerate(controls):
      maturity=n%5;answer=Answer(assessment_id=assessment.id,control_id=c.id,maturity=maturity,note="Synthetic demo response; replace with organisation evidence.");db.add(answer);rows.append({"id":c.code,"domain":c.domain,"title":c.title,"guidance":c.guidance,"weight":c.weight,"maturity":maturity,"na":False,"note":answer.note})
    assessment.snapshot=calculate_score(rows);assessment.score=assessment.snapshot["overall"]
    for kind,data in [("task",{"title":"Review access control evidence","status":"In Progress","priority":"High"}),("task",{"title":"Document retention schedule","status":"Open","priority":"Medium"}),("ropa",{"activity":"Synthetic customer support","purpose":"Respond to customer enquiries","personal_data_categories":"Contact details","data_principal_categories":"Customers","retention_period":"Internal policy","processor_details":"Example processor","cross_border_transfer":"Review required"}),("risk",{"description":"Sample data access risk","likelihood":2,"impact":4,"rating":8,"treatment_action":"Review access controls","status":"Open"}),("request",{"type":"access","received_date":"2026-01-15","status":"Resolved","correspondence_notes":"Synthetic sample request","resolution":"Sample response recorded"}),("breach",{"facts":"Synthetic tabletop scenario","severity":"Low","timeline":[],"containment_actions":"Scenario contained","review_notes":"Exercise record","draft_notification":"Draft only; human review required"})]:db.add(Record(org_id=org.id,kind=kind,data=data))
  db.commit()
print("Seed complete. Demo password: NyasiDemo2026!")
