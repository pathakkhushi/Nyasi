from app.db import SessionLocal
from app.models import Control,User,Record
from tests.conftest import register,headers

def test_signup_login_and_org_isolation(client):
    first=register(client,"one@nyasi-test.com","One Org")
    second=register(client,"two@nyasi-test.com","Two Org")
    assert first["user"]["role"]=="Administrator"
    assert first["user"]["org_id"]!=second["user"]["org_id"]
    login=client.post("/api/v1/auth/login",json={"email":"one@nyasi-test.com","password":"A-strong-password-2026"})
    assert login.status_code==200
    with SessionLocal() as db:
        db.add(Control(domain="Security Safeguards",code="S.1",title="Test control",description="Test",guidance="Test",reference="Sample"));db.commit()
    one=client.post("/api/v1/assessments",json={"title":"Test assessment"},headers=headers(first["access_token"]))
    two=client.post("/api/v1/assessments",json={"title":"Other assessment"},headers=headers(second["access_token"]))
    assessment_id=one.json()["id"]
    assert client.get(f"/api/v1/assessments/{assessment_id}",headers=headers(second["access_token"])).status_code==404
    assert two.status_code==200

def test_role_guards_and_owner_only_answers(client):
    admin=register(client)
    token=headers(admin["access_token"])
    with SessionLocal() as db:
        control=Control(domain="Security Safeguards",code="S.1",title="Test control",description="Test",guidance="Test",reference="Sample")
        db.add(control);db.commit();control_id=control.id
    owner_response=client.post("/api/v1/users",json={"email":"owner@nyasi-test.com","password":"A-strong-password-2026","role":"Control Owner"},headers=token)
    assert owner_response.status_code==200,owner_response.text
    owner=owner_response.json()
    assessment=client.post("/api/v1/assessments",json={"title":"Test assessment"},headers=token).json()
    ans=client.get(f"/api/v1/assessments/{assessment['id']}",headers=token).json()["answers"][0]
    client.put(f"/api/v1/assessments/{assessment['id']}/answers/{control_id}",json={"maturity":None,"note":"","na":False,"owner_id":owner["id"]},headers=token)
    owner_login=client.post("/api/v1/auth/login",json={"email":"owner@nyasi-test.com","password":"A-strong-password-2026"}).json()
    owner_headers=headers(owner_login["access_token"])
    assert len(client.get(f"/api/v1/assessments/{assessment['id']}",headers=owner_headers).json()["answers"])==1
    assert client.get("/api/v1/users",headers=owner_headers).status_code==403
    assert client.post("/api/v1/assessments",json={"title":"Forbidden"},headers=owner_headers).status_code==403
    task=client.post("/api/v1/tasks",json={"kind":"task","data":{"title":"Assigned task","owner_id":owner["id"]}},headers=token).json()
    assert len(client.get("/api/v1/tasks",headers=owner_headers).json())==1
    updated=client.put(f"/api/v1/records/{task['id']}",json={"kind":"task","data":{"owner_id":owner["id"],"status":"Done"}},headers=owner_headers)
    assert updated.status_code==200 and updated.json()["status"]=="Done"

def test_assessment_submit_review_and_report(client):
    admin=register(client)
    token=headers(admin["access_token"])
    with SessionLocal() as db:
        db.add(Control(domain="Security Safeguards",code="S.1",title="Test control",description="Test",guidance="Test",reference="Sample"));db.commit()
    assessment=client.post("/api/v1/assessments",json={"title":"Test assessment"},headers=token).json()
    detail=client.get(f"/api/v1/assessments/{assessment['id']}",headers=token).json()
    assert client.post(f"/api/v1/assessments/{assessment['id']}/submit",headers=token).status_code==400
    for ans in detail["answers"]:
        client.put(f"/api/v1/assessments/{assessment['id']}/answers/{ans['control_id']}",json={"maturity":3,"note":"Evidence checked","na":False},headers=token)
    submitted=client.post(f"/api/v1/assessments/{assessment['id']}/submit",headers=token)
    assert submitted.status_code==200 and submitted.json()["snapshot"]["overall"]==75
    assert client.post(f"/api/v1/assessments/{assessment['id']}/review?decision=approve",headers=token).json()["status"]=="Approved"
    report=client.get(f"/api/v1/reports/{assessment['id']}.pdf",headers=token)
    assert report.status_code==200,report.text
    assert report.headers["content-type"]=="application/pdf"

def test_catalogue_configuration_is_organisation_scoped(client):
    admin=register(client)
    other=register(client,"other@nyasi-test.com","Other")
    with SessionLocal() as db:
        control=Control(domain="Security Safeguards",code="S.1",title="Test control",description="Test",guidance="Test",reference="Sample")
        db.add(control);db.commit();control_id=control.id
    configured=client.put(f"/api/v1/controls/{control_id}?active=false&weight=4",headers=headers(admin["access_token"]))
    assert configured.status_code==200
    assert client.get("/api/v1/controls",headers=headers(admin["access_token"])).json()==[]
    assert len(client.get("/api/v1/controls",headers=headers(other["access_token"])).json())==1
    updated_for_other=client.put(f"/api/v1/controls/{control_id}?active=true&weight=5",headers=headers(other["access_token"]))
    assert updated_for_other.status_code==200
    assert client.get("/api/v1/controls",headers=headers(admin["access_token"])).json()==[]
    assert client.get("/api/v1/controls",headers=headers(other["access_token"])).json()[0]["weight"]==5

def test_role_matrix_for_records_and_append_only_audit(client):
    admin=register(client)
    root=headers(admin["access_token"])
    for role,email in [("DPO","dpo@nyasi-test.com"),("Control Owner","owner@nyasi-test.com"),("Auditor","auditor@nyasi-test.com")]:
        client.post("/api/v1/users",json={"email":email,"password":"A-strong-password-2026","role":role},headers=root)
    tokens={role:headers(client.post("/api/v1/auth/login",json={"email":email,"password":"A-strong-password-2026"}).json()["access_token"]) for role,email in [("DPO","dpo@nyasi-test.com"),("Control Owner","owner@nyasi-test.com"),("Auditor","auditor@nyasi-test.com")]}
    for role in ("Control Owner","Auditor"):
        assert client.post("/api/v1/tasks",json={"kind":"task","data":{"title":"Denied"}},headers=tokens[role]).status_code==403
    assert client.get("/api/v1/risks",headers=tokens["Control Owner"]).status_code==403
    assert client.get("/api/v1/risks",headers=tokens["Auditor"]).status_code==200
    assert client.get("/api/v1/audit",headers=tokens["Auditor"]).status_code==200
    assert client.get("/api/v1/audit",headers=tokens["Control Owner"]).status_code==403
    assert client.post("/api/v1/evidence",files={"file":("malware.exe",b"bad","application/octet-stream")},headers=tokens["Auditor"]).status_code==403
    assert client.put("/api/v1/audit/1",json={},headers=root).status_code in (404,405)
    assert client.delete("/api/v1/audit/1",headers=root).status_code in (404,405)

def test_evidence_upload_download_hash_and_task_link(client,tmp_path,monkeypatch):
    from app.core import config
    monkeypatch.setattr(config.settings,"evidence_dir",str(tmp_path))
    admin=register(client)
    token=headers(admin["access_token"])
    task=client.post("/api/v1/tasks",json={"kind":"task","data":{"title":"Close gap","owner_id":None}},headers=token).json()
    uploaded=client.post("/api/v1/evidence",data={"task_id":str(task["id"])},files={"file":("evidence.txt",b"synthetic evidence","text/plain")},headers=token)
    assert uploaded.status_code==200 and uploaded.json()["task_id"]==task["id"]
    downloaded=client.get(f"/api/v1/evidence/{uploaded.json()['id']}",headers=token)
    assert downloaded.status_code==200 and downloaded.content==b"synthetic evidence"
    with SessionLocal() as db:
        evidence=db.get(Record,uploaded.json()["id"]);stored=evidence.data["stored"]
    (tmp_path/stored).write_bytes(b"tampered")
    assert client.get(f"/api/v1/evidence/{uploaded.json()['id']}",headers=token).status_code==409
    assert client.post("/api/v1/evidence",files={"file":("evidence.exe",b"bad","application/octet-stream")},headers=token).status_code==400
