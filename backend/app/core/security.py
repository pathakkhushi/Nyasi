from datetime import datetime, timedelta, timezone
import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from app.core.config import settings
pwd=PasswordHasher()
ALG="HS256"
def hash_password(value:str)->str: return pwd.hash(value)
def check_password(value:str,hashed:str)->bool:
    try:return pwd.verify(hashed,value)
    except VerifyMismatchError:return False
def token_for(user_id:int,org_id:int,role:str)->str:
    return jwt.encode({"sub":str(user_id),"org":org_id,"role":role,"exp":datetime.now(timezone.utc)+timedelta(minutes=30)},settings.jwt_secret,algorithm=ALG)
