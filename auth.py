from fastapi import Header, HTTPException


def get_current_user_id(authorization: str = Header(default="")) -> str:
    """Returns the id of the logged-in user from the Bearer token.

    TEMPORARY: treats the token itself as the user id so we can develop.
    This is NOT secure. Before deploying, replace the body with Member 1's
    real token check (e.g. decode the JWT and return its user id).
    """
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not logged in")
    token = authorization[7:].strip()
    if not token:
        raise HTTPException(status_code=401, detail="Not logged in")
    return token