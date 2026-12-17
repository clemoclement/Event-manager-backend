def get_current_user(token = Depends(...)):
    decoded = auth.verify_id_token(token)  # REAL Firebase verify
    return decoded["uid"]  # Must return UID, not email, not True

def require_organizer(uid = Depends(get_current_user)):
    doc = db.collection("users").document(uid).get()
    if not doc.exists or doc.to_dict().get("role") != "organizer":
        raise HTTPException(403, "Organizer only")
    return uid
