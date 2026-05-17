from django.db import models


class MpesaConfig(models.Model):
    """Admin-configurable M-Pesa Daraja API settings."""
    name = models.CharField(max_length=100, default="Default M-Pesa Config")
    is_active = models.BooleanField(default=True, help_text="Only one config should be active at a time.")

    consumer_key = models.CharField(max_length=255, help_text="M-Pesa Daraja Consumer Key")
    consumer_secret = models.CharField(max_length=255, help_text="M-Pesa Daraja Consumer Secret")
    business_short_code = models.CharField(max_length=20, help_text="Till number for Buy Goods Online (e.g. 4125331)")
    party_b = models.CharField(max_length=20, default="4125331", help_text="Party B (Till number) - same as business_short_code for Buy Goods")
    passkey = models.CharField(max_length=500, help_text="Lipa Na M-Pesa Online Passkey")
    callback_url = models.URLField(default='https://skillfam.com/payments/callback/', help_text="M-Pesa STK Push Callback URL")

    ENVIRONMENT_CHOICES = [
        ('sandbox', 'Sandbox (Testing)'),
        ('production', 'Production (Live)'),
    ]
    environment = models.CharField(max_length=20, choices=ENVIRONMENT_CHOICES, default='sandbox')



    # Buy Goods Online only
    transaction_type = models.CharField(max_length=50, default='CustomerBuyGoodsOnline', editable=False)
    account_reference = models.CharField(max_length=100, default='TalaMkopo')
    transaction_desc = models.CharField(max_length=100, default='Loan Tax Payment')

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "M-Pesa Configuration"
        verbose_name_plural = "M-Pesa Configurations"

    def __str__(self):
        return f"{self.name} ({self.environment}) {'[ACTIVE]' if self.is_active else ''}"

    @property
    def base_url(self):
        if self.environment == 'production':
            return 'https://api.safaricom.co.ke'
        return 'https://sandbox.safaricom.co.ke'

    def save(self, *args, **kwargs):
        if self.is_active:
            MpesaConfig.objects.exclude(pk=self.pk).update(is_active=False)
        super().save(*args, **kwargs)


class MpesaTransaction(models.Model):
    """Records every M-Pesa STK Push transaction."""
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('success', 'Success'),
        ('failed', 'Failed'),
        ('cancelled', 'Cancelled'),
        ('timeout', 'Timeout'),
    ]

    phone_number = models.CharField(max_length=20)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    loan_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    applicant_name = models.CharField(max_length=200, blank=True)
    national_id = models.CharField(max_length=20, blank=True)
    loan_type = models.CharField(max_length=50, blank=True)

    merchant_request_id = models.CharField(max_length=100, blank=True)
    checkout_request_id = models.CharField(max_length=100, blank=True, db_index=True)
    response_code = models.CharField(max_length=10, blank=True)
    response_description = models.TextField(blank=True)
    customer_message = models.TextField(blank=True)

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    result_code = models.CharField(max_length=10, blank=True)
    result_desc = models.TextField(blank=True)
    mpesa_receipt_number = models.CharField(max_length=50, blank=True)
    transaction_date = models.CharField(max_length=20, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "M-Pesa Transaction"
        verbose_name_plural = "M-Pesa Transactions"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.phone_number} - Ksh {self.amount} - {self.status}"
