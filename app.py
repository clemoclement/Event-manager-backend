import os
from flask import Flask
from flask_cors import CORS
import firebase_admin
from firebase_admin import credentials

from rsvp_api import rsvp_bp
# Other members add their blueprints here, for example:
# from auth_api import auth_bp
# from events_api import events_bp

# Start Firebase only once
if not firebase_admin._apps:
    cred = credentials.Certificate(
        os.environ.get("FIREBASE_KEY_PATH", "serviceAccountKey.json")
    )
    firebase_admin.initialize_app(cred)

app = Flask(__name__)
CORS(app)

app.register_blueprint(rsvp_bp)
# app.register_blueprint(auth_bp)
# app.register_blueprint(events_bp)

if __name__ == "__main__":
    app.run(debug=True, port=5000)