from datetime import datetime, timezone
from sqlalchemy import String, Integer, Float, Boolean, DateTime, ForeignKey, Text, JSON, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.db import Base

def utc_now():return datetime.now(timezone.utc)

class Organization(Base):
    __tablename__="organizations"
    id: Mapped[int]=mapped_column(primary_key=True)
    name: Mapped[str]=mapped_column(String(200))
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utc_now)
class User(Base):
    __tablename__="users"
    id: Mapped[int]=mapped_column(primary_key=True)
    org_id: Mapped[int]=mapped_column(ForeignKey("organizations.id"),index=True)
    email: Mapped[str]=mapped_column(String(320),unique=True,index=True)
    password_hash: Mapped[str]=mapped_column(String(300))
    role: Mapped[str]=mapped_column(String(30),default="Administrator")
    active: Mapped[bool]=mapped_column(Boolean,default=True)
class Control(Base):
    __tablename__="controls"
    id: Mapped[int]=mapped_column(primary_key=True)
    domain: Mapped[str]=mapped_column(String(100),index=True)
    code: Mapped[str]=mapped_column(String(20),unique=True)
    title: Mapped[str]=mapped_column(String(200))
    description: Mapped[str]=mapped_column(Text)
    guidance: Mapped[str]=mapped_column(Text)
    reference: Mapped[str]=mapped_column(String(120))
    weight: Mapped[float]=mapped_column(Float,default=1)
    active: Mapped[bool]=mapped_column(Boolean,default=True)
class OrgControl(Base):
    __tablename__="org_controls"
    __table_args__=(UniqueConstraint("org_id","control_id",name="uq_org_control"),)
    id: Mapped[int]=mapped_column(primary_key=True)
    org_id: Mapped[int]=mapped_column(ForeignKey("organizations.id"),index=True)
    control_id: Mapped[int]=mapped_column(ForeignKey("controls.id"),index=True)
    active: Mapped[bool]=mapped_column(Boolean,default=True)
    weight: Mapped[float]=mapped_column(Float,default=1)
class Assessment(Base):
    __tablename__="assessments"
    id: Mapped[int]=mapped_column(primary_key=True)
    org_id: Mapped[int]=mapped_column(ForeignKey("organizations.id"),index=True)
    title: Mapped[str]=mapped_column(String(200))
    status: Mapped[str]=mapped_column(String(30),default="Draft")
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utc_now)
    score: Mapped[float|None]=mapped_column(Float,nullable=True)
    snapshot: Mapped[dict|None]=mapped_column(JSON,nullable=True)
class Answer(Base):
    __tablename__="answers"
    id: Mapped[int]=mapped_column(primary_key=True)
    assessment_id: Mapped[int]=mapped_column(ForeignKey("assessments.id"),index=True)
    control_id: Mapped[int]=mapped_column(ForeignKey("controls.id"))
    maturity: Mapped[int|None]=mapped_column(Integer,nullable=True)
    note: Mapped[str]=mapped_column(Text,default="")
    na: Mapped[bool]=mapped_column(Boolean,default=False)
    owner_id: Mapped[int|None]=mapped_column(ForeignKey("users.id"),nullable=True)
class AuditLog(Base):
    __tablename__="audit_logs"
    id: Mapped[int]=mapped_column(primary_key=True)
    org_id: Mapped[int]=mapped_column(index=True)
    user_id: Mapped[int|None]=mapped_column(nullable=True)
    action: Mapped[str]=mapped_column(String(100))
    detail: Mapped[str]=mapped_column(Text,default="")
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utc_now)
class Record(Base):
    __tablename__="records"
    id: Mapped[int]=mapped_column(primary_key=True)
    org_id: Mapped[int]=mapped_column(index=True)
    kind: Mapped[str]=mapped_column(String(30),index=True)
    data: Mapped[dict]=mapped_column(JSON)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utc_now)
