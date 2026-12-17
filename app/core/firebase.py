import firebase_admin
from firebase_admin import credentials, firestore, auth
import os

if not firebase_admin._apps:
    cred_path = os.getenv("FIREBASE_CRED", "serviceAccountKey.json")
    cred = credentials.Certificate(cred_path)
    firebase_admin.initialize_app(cred)

db = firestore.client()
