import json
import logging
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from .models import MpesaTransaction
from .services import stk_push, check_transaction_status

logger = logging.getLogger(__name__)


@csrf_exempt
@require_POST
def initiate_stk_push(request):
    try:
        data = json.loads(request.body)
        phone = data.get('phone', '').strip()
        amount = data.get('amount', 0)
        loan_amount = data.get('loan_amount', 0)
        applicant_name = data.get('name', '')
        national_id = data.get('national_id', '')
        loan_type = data.get('loan_type', '')

        if not phone or not amount:
            return JsonResponse({'success': False, 'error': 'Phone and amount are required.'}, status=400)

        result = stk_push(phone, amount, loan_amount, applicant_name, national_id, loan_type)
        return JsonResponse(result)
    except Exception as e:
        logger.error(f"STK push view error: {e}")
        return JsonResponse({'success': False, 'error': 'Server error. Please try again.'}, status=500)


@csrf_exempt
def mpesa_callback(request):
    """Receives M-Pesa payment callback from Safaricom."""
    try:
        data = json.loads(request.body)
        logger.info(f"M-Pesa Callback received: {json.dumps(data)}")

        body = data.get('Body', {})
        stk_callback = body.get('stkCallback', {})
        checkout_request_id = stk_callback.get('CheckoutRequestID', '')
        result_code = str(stk_callback.get('ResultCode', ''))
        result_desc = stk_callback.get('ResultDesc', '')

        try:
            transaction = MpesaTransaction.objects.get(checkout_request_id=checkout_request_id)
            transaction.result_code = result_code
            transaction.result_desc = result_desc

            if result_code == '0':
                transaction.status = 'success'
                # Extract receipt from callback metadata
                callback_metadata = stk_callback.get('CallbackMetadata', {})
                items = callback_metadata.get('Item', [])
                for item in items:
                    if item.get('Name') == 'MpesaReceiptNumber':
                        transaction.mpesa_receipt_number = item.get('Value', '')
                    elif item.get('Name') == 'TransactionDate':
                        transaction.transaction_date = str(item.get('Value', ''))
            elif result_code == '1032':
                transaction.status = 'cancelled'
            elif result_code == '1037':
                transaction.status = 'timeout'
            else:
                transaction.status = 'failed'

            transaction.save()
        except MpesaTransaction.DoesNotExist:
            logger.warning(f"Transaction not found for CheckoutRequestID: {checkout_request_id}")

    except Exception as e:
        logger.error(f"Callback processing error: {e}")

    return JsonResponse({'ResultCode': 0, 'ResultDesc': 'Accepted'})


def transaction_status(request, checkout_request_id):
    result = check_transaction_status(checkout_request_id)
    return JsonResponse(result)
