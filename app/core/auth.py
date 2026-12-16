
from fastapi import HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from firebase_admin import auth as firebase_auth

# Importing db ensures the shared Firebase configuration is initialized.
from app.core.firebase import db

security = HTTPBearer()


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    try:
        decoded_token = firebase_auth.verify_id_token(
            credentials.credentials
        )

        return decoded_token["uid"]

    except Exception:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired authentication token"
        )
def get_user_role(uid: str):
    doc = db.collection("users").document(uid).get()
    if doc.exists:
        return doc.to_dict().get("role", "attendee")
    return "attendee"
