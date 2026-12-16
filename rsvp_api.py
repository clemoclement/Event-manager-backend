from flask import Blueprint, request, jsonify
from firebase_admin import firestore

rsvp_bp = Blueprint("rsvp", __name__)

VALID_STATUSES = ["Going", "Interested"]

def get_db():
    return firestore.client()

# Save an RSVP, or change its status (only ONE RSVP per user per event)
@rsvp_bp.route("/api/rsvp", methods=["POST"])
def save_rsvp():
    data = request.get_json() or {}
    user_id = data.get("userId")
    event_id = data.get("eventId")
    status = data.get("status")

    if not user_id or not event_id:
        return jsonify({"error": "userId and eventId are required"}), 400
    if status not in VALID_STATUSES:
        return jsonify({"error": "Status must be Going or Interested"}), 400

    ref = get_db().collection("rsvps").document(f"{user_id}_{event_id}")
    doc = ref.get()

    if doc.exists:
        if doc.to_dict().get("status") == status:
            return jsonify({"error": f"You already RSVPed as {status}"}), 409
        ref.update({"status": status})
        return jsonify({"message": "RSVP updated"})

    ref.set({
        "userId": user_id,
        "eventId": event_id,
        "status": status,
        "createdAt": firestore.SERVER_TIMESTAMP,
    })
    return jsonify({"message": "RSVP saved"}), 201

# Cancel an RSVP
@rsvp_bp.route("/api/rsvp/<event_id>", methods=["DELETE"])
def cancel_rsvp(event_id):
    user_id = request.args.get("userId")
    if not user_id:
        return jsonify({"error": "userId is required"}), 400
    get_db().collection("rsvps").document(f"{user_id}_{event_id}").delete()
    return jsonify({"message": "RSVP cancelled"})

# Current status for one event (null if no RSVP yet)
@rsvp_bp.route("/api/rsvp/<event_id>", methods=["GET"])
def rsvp_status(event_id):
    user_id = request.args.get("userId")
    doc = get_db().collection("rsvps").document(f"{user_id}_{event_id}").get()
    return jsonify({"status": doc.to_dict().get("status") if doc.exists else None})

# All of this user's RSVPs, with status
@rsvp_bp.route("/api/my-rsvps", methods=["GET"])
def my_rsvps():
    user_id = request.args.get("userId")
    db = get_db()
    events = []
    for r in db.collection("rsvps").where("userId", "==", user_id).stream():
        rsvp = r.to_dict()
        event = db.collection("events").document(rsvp["eventId"]).get()
        if event.exists:
            events.append({"id": event.id, "status": rsvp["status"], **event.to_dict()})
    return jsonify(events)