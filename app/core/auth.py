from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from firebase_admin import auth
from app.core.firebase import db

security = HTTPBearer()

def get_current_user(creds: HTTPAuthorizationCredentials = Depends(security)):
    try:
        decoded = auth.verify_id_token(creds.credentials)
        return decoded["uid"]  # <-- returns UID, as requested
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid token")

# 5. Role verification
def require_organizer(uid: str = Depends(get_current_user)):
    doc = db.collection("users").document(uid).get()
    if not doc.exists or doc.to_dict().get("role") != "organizer":
        raise HTTPException(status_code=403, detail="Organizers only")
    return uid
