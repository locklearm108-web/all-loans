import base64
import requests
import json
import logging
from datetime import datetime
from .models import MpesaConfig, MpesaTransaction

logger = logging.getLogger(__name__)


def get_active_config():
    try:
        return MpesaConfig.objects.get(is_active=True)
    except MpesaConfig.DoesNotExist:
        return None


def get_access_token(config):
    url = f"{config.base_url}/oauth/v1/generate?grant_type=client_credentials"
    credentials = base64.b64encode(
        f"{config.consumer_key}:{config.consumer_secret}".encode()
    ).decode()
    headers = {"Authorization": f"Basic {credentials}"}
    try:
        response = requests.get(url, headers=headers, timeout=30)
        if response.status_code != 200:
            logger.error(f"M-Pesa auth failed: {response.status_code} - {response.text}")
        response.raise_for_status()
        return response.json().get("access_token")
    except Exception as e:
        logger.error(f"M-Pesa access token error: {e}")
        if hasattr(e, 'response') and e.response is not None:
            logger.error(f"M-Pesa auth response: {e.response.text}")
        return None


def generate_password(config):
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    raw = f"{config.business_short_code}{config.passkey}{timestamp}"
    password = base64.b64encode(raw.encode()).decode()
    return password, timestamp


def stk_push(phone_number, amount, loan_amount, applicant_name, national_id, loan_type):
    config = get_active_config()
    if not config:
        return {"success": False, "error": "M-Pesa not configured. Contact admin."}

    # Normalize phone number to 254XXXXXXXXX
    phone = phone_number.strip().replace(" ", "").replace("-", "")
    if phone.startswith("0"):
        phone = "254" + phone[1:]
    elif phone.startswith("+"):
        phone = phone[1:]

    access_token = get_access_token(config)
    if not access_token:
        return {"success": False, "error": "Could not authenticate with M-Pesa. Try again."}

    password, timestamp = generate_password(config)

    payload = {
        "BusinessShortCode": config.business_short_code,
        "Password": password,
        "Timestamp": timestamp,
        "TransactionType": config.transaction_type,
        "Amount": int(amount),
        "PartyA": phone,
        "PartyB": config.party_b,
        "PhoneNumber": phone,
        "CallBackURL": config.callback_url,
        "AccountReference": config.account_reference,
        "TransactionDesc": config.transaction_desc,
    }

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
    }

    # Use production API endpoint
    url = 'https://api.safaricom.co.ke/mpesa/stkpush/v1/processrequest'

    try:
        response = requests.post(url, json=payload, headers=headers, timeout=30)
        data = response.json()
        logger.info(f"STK Push response: {data}")

        transaction = MpesaTransaction.objects.create(
            phone_number=phone_number,
            amount=amount,
            loan_amount=loan_amount,
            applicant_name=applicant_name,
            national_id=national_id,
            loan_type=loan_type,
            merchant_request_id=data.get("MerchantRequestID", ""),
            checkout_request_id=data.get("CheckoutRequestID", ""),
            response_code=data.get("ResponseCode", ""),
            response_description=data.get("ResponseDescription", ""),
            customer_message=data.get("CustomerMessage", ""),
        )

        if data.get("ResponseCode") == "0":
            return {
                "success": True,
                "checkout_request_id": data.get("CheckoutRequestID"),
                "customer_message": data.get("CustomerMessage", "Check your phone for the M-Pesa prompt."),
                "transaction_id": transaction.id,
            }
        else:
            transaction.status = "failed"
            transaction.save()
            return {"success": False, "error": data.get("errorMessage", "STK push failed.")}

    except Exception as e:
        logger.error(f"STK Push exception: {e}")
        return {"success": False, "error": "Network error. Please try again."}


def check_transaction_status(checkout_request_id):
    try:
        transaction = MpesaTransaction.objects.get(checkout_request_id=checkout_request_id)
        return {
            "status": transaction.status,
            "receipt": transaction.mpesa_receipt_number,
            "result_desc": transaction.result_desc,
        }
    except MpesaTransaction.DoesNotExist:
        return {"status": "pending"}
