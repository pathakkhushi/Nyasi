from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import jwt
from sqlalchemy.orm import Session
from app.db import get_db
from app.models import User
from app.core.config import settings

bearer=HTTPBearer(auto_error=False)
def current_user(auth:HTTPAuthorizationCredentials|None=Depends(bearer),db:Session=Depends(get_db)):
    if not auth: raise HTTPException(401,"Authentication required")
    try: claims=jwt.decode(auth.credentials,settings.jwt_secret,algorithms=["HS256"]); user=db.get(User,int(claims["sub"]))
    except (jwt.PyJWTError,ValueError,KeyError): user=None
    if not user or not user.active: raise HTTPException(401,"Invalid credentials")
    return user
def allow(*roles):
    def guard(user:User=Depends(current_user)):
        if user.role not in roles: raise HTTPException(403,"Insufficient permissions")
        return user
    return guard
