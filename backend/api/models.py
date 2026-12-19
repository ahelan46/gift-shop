import secrets
from django.contrib.auth.models import User
from django.db import models


class ApiAuthToken(models.Model):
    """Bearer token issued to decoupled frontend clients (Customer & Manager)."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='api_tokens')
    key = models.CharField(max_length=64, unique=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    @classmethod
    def issue_for_user(cls, user):
        token = secrets.token_hex(32)
        return cls.objects.create(user=user, key=token)

    def __str__(self):
        return f"Token({self.user.username})"


class PendingRazorpayCheckout(models.Model):
    """Stores pending Razorpay order checkout details for decoupled API clients."""
    razorpay_order_id = models.CharField(max_length=100, unique=True, db_index=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
    guest_session_id = models.CharField(max_length=120, blank=True, default='')
    amount_paise = models.PositiveIntegerField(default=0)
    payload_json = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"PendingRazorpay({self.razorpay_order_id})"
