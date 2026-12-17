cat > app/core/firebase.py <<'EOF'
import os

import firebase_admin
from firebase_admin import credentials, firestore


if not firebase_admin._apps:
    cred_path = (
        os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
        or os.getenv("FIREBASE_CRED")
        or "serviceAccountKey.json"
    )

    cred = credentials.Certificate(cred_path)
    firebase_admin.initialize_app(cred)


db = firestore.client()
EOF