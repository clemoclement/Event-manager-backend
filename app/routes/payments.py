import base64
import os
import re
from datetime import datetime, timedelta, timezone

import requests
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from app.core.auth import get_current_user
from app.core.firebase import db
from app.services import event_service

load_dotenv()

BASE_URL = os.getenv("MPESA_BASE_URL", "https://sandbox.safaricom.co.ke")
SERVICE_FEE = int(os.getenv("SERVICE_FEE", "1"))  # KES, set on the server only
router = APIRouter(prefix="/payments", tags=["Payments"])


class PayRequest(BaseModel):
    event_id: str
    phone: str


def daraja(path: str, payload: dict) -> requests.Response:
    """Send a signed request to Daraja."""
    token = requests.get(
        f"{BASE_URL}/oauth/v1/generate?grant_type=client_credentials",
        auth=(os.environ["MPESA_CONSUMER_KEY"], os.environ["MPESA_CONSUMER_SECRET"]),
        timeout=30,
    )
    token.raise_for_status()

    shortcode = os.environ["MPESA_SHORTCODE"]
    timestamp = datetime.now(timezone(timedelta(hours=3))).strftime("%Y%m%d%H%M%S")
    password = base64.b64encode(
        f"{shortcode}{os.environ['MPESA_PASSKEY']}{timestamp}".encode()
    ).decode()

    return requests.post(
        f"{BASE_URL}{path}",
        headers={"Authorization": f"Bearer {token.json()['access_token']}"},
        json={"BusinessShortCode": shortcode, "Password": password,
              "Timestamp": timestamp, **payload},
        timeout=30,
    )


def confirm(checkout_id: str) -> str:
    """Ask Safaricom for the real result and save it. RSVP only if paid."""
    ref = db.collection("payments").document(checkout_id)
    snapshot = ref.get()
    if not snapshot.exists:
        return "unknown"
    payment = snapshot.to_dict()
    if payment["status"] != "pending":
        return payment["status"]

    try:
        response = daraja("/mpesa/stkpushquery/v1/query",
                          {"CheckoutRequestID": checkout_id})
        code = response.json().get("ResultCode")
    except (requests.RequestException, ValueError):
        return "pending"
    if code is None or str(code) == "4999":  # still processing
        return "pending"

    status = "paid" if str(code) == "0" else "failed"
    if status == "paid":
        rsvp_id = f"{payment['event_id']}_{payment['user_id']}"
        db.collection("rsvps").document(rsvp_id).set(
            {"event_id": payment["event_id"], "user_id": payment["user_id"],
             "payment_id": checkout_id},
            merge=True,
        )
    ref.update({"status": status})
    return status


@router.post("/rsvp")
def pay_for_rsvp(body: PayRequest, user_id: str = Depends(get_current_user)):
    if event_service.get_event(body.event_id) is None:
        raise HTTPException(404, "Event not found")

    match = re.fullmatch(r"(?:\+?254|0)([17]\d{8})", body.phone.replace(" ", ""))
    if not match:
        raise HTTPException(400, "Enter a valid Safaricom number")
    phone = "254" + match.group(1)

    try:
        response = daraja("/mpesa/stkpush/v1/processrequest", {
            "TransactionType": "CustomerPayBillOnline",
            "Amount": SERVICE_FEE,
            "PartyA": phone,
            "PartyB": os.environ["MPESA_SHORTCODE"],
            "PhoneNumber": phone,
            "CallBackURL": os.environ["MPESA_CALLBACK_URL"],
            "AccountReference": body.event_id[:12],
            "TransactionDesc": "RSVP fee",
        })
        response.raise_for_status()
    except requests.RequestException as error:
        print(f"M-Pesa error: {error}")
        raise HTTPException(502, "Could not start the payment")

    checkout_id = response.json()["CheckoutRequestID"]
    db.collection("payments").document(checkout_id).set(
        {"event_id": body.event_id, "user_id": user_id,
         "amount": SERVICE_FEE, "status": "pending"}
    )
    return {"checkout_id": checkout_id}


@router.post("/callback")
async def callback(request: Request):
    data = await request.json()
    confirm(data["Body"]["stkCallback"]["CheckoutRequestID"])
    return {"ResultCode": 0, "ResultDesc": "Accepted"}


@router.get("/{checkout_id}")
def payment_status(checkout_id: str, user_id: str = Depends(get_current_user)):
    snapshot = db.collection("payments").document(checkout_id).get()
    if not snapshot.exists or snapshot.to_dict()["user_id"] != user_id:
        raise HTTPException(404, "Payment not found")
    return {"status": confirm(checkout_id)}