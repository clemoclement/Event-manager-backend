from flask import Flask
from flask_cors import CORS
import firebase_admin
from firebase_admin import credentials
from rsvp_api import rsvp_bp

cred = credentials.Certificate("serviceAccountKey.json")
firebase_admin.initialize_app(cred)

app = Flask(__name__)
CORS(app)
app.register_blueprint(rsvp_bp)

if __name__ == "__main__":
    app.run(debug=True, port=5000)