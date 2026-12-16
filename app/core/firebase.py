
import os

import firebase_admin
from firebase_admin import credentials, firestore


if not firebase_admin._apps:
    credential_path = os.getenv(
        "GOOGLE_APPLICATION_CREDENTIALS",
        "serviceAccountKey.json"
    )

    cred = credentials.Certificate(credential_path)
    firebase_admin.initialize_app(cred)


db = firestore.client()
