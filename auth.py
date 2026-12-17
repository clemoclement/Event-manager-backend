from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from firebase_admin import auth as firebase_auth
from app.core.firebase import db

security = HTTPBearer()

def get_current_user(creds: HTTPAuthorizationCredentials = Depends(security)):
    try:
        decoded = firebase_auth.verify_id_token(creds.credentials)
        return decoded["uid"]
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

def require_organizer(uid: str = Depends(get_current_user)):
    if db is None:
        raise HTTPException(status_code=503, detail="Firestore not available")
    doc = db.collection("users").document(uid).get()
    if not doc.exists or doc.to_dict().get("role") != "organizer":
        raise HTTPException(status_code=403, detail="Organizer only")
    return uid
