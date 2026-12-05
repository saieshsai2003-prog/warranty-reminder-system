"""Reminder notification model for warranty expiration alerts."""

from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone

from products.models import Product
from warranties.models import Warranty


class ReminderNotification(models.Model):
    """Stores in-app and email reminder notifications for a product warranty."""

    class Interval(models.IntegerChoices):
        THIRTY_DAYS = 30, '30 Days Before Expiry'
        SEVEN_DAYS = 7, '7 Days Before Expiry'
        ONE_DAY = 1, '1 Day Before Expiry'
        EXPIRED = 0, 'Warranty Expired'

    class Status(models.TextChoices):
        UNREAD = 'unread', 'Unread'
        READ = 'read', 'Read'
        DISMISSED = 'dismissed', 'Dismissed'

    class EmailStatus(models.TextChoices):
        NOT_APPLICABLE = 'not_applicable', 'In-App Only'
        PENDING = 'pending', 'Pending'
        SENT = 'sent', 'Sent'
        SKIPPED_NOT_CONFIGURED = 'skipped_not_configured', 'SMTP Not Configured'
        SKIPPED_USER_DISABLED = 'skipped_user_disabled', 'User Disabled Emails'
        FAILED = 'failed', 'Failed'

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='reminders',
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='reminders',
    )
    warranty = models.ForeignKey(
        Warranty,
        on_delete=models.CASCADE,
        related_name='reminders',
    )
    interval_days = models.PositiveSmallIntegerField(choices=Interval.choices)
    target_expiry_date = models.DateField()
    title = models.CharField(max_length=200)
    message = models.TextField()
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.UNREAD,
    )
    email_status = models.CharField(
        max_length=30,
        choices=EmailStatus.choices,
        default=EmailStatus.PENDING,
    )
    email_sent_at = models.DateTimeField(null=True, blank=True)
    email_error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['target_expiry_date', '-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['warranty', 'interval_days', 'target_expiry_date'],
                name='unique_warranty_interval_expiry_reminder',
            ),
        ]
        indexes = [
            models.Index(fields=['user', 'status']),
            models.Index(fields=['user', 'target_expiry_date']),
        ]

    def __str__(self):
        return f'{self.product.name} - {self.get_interval_days_display()}'

    @property
    def days_remaining(self) -> int:
        return (self.warranty.expiry_date - timezone.localdate()).days
