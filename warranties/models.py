"""Warranty model with automatic expiry and status calculations."""

from datetime import date

from dateutil.relativedelta import relativedelta
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from products.models import Product


class Warranty(models.Model):
    """Tracks warranty dates, duration, and status for a product."""

    EXPIRING_SOON_DAYS = 30

    class Status(models.TextChoices):
        ACTIVE = 'active', 'Active'
        EXPIRING_SOON = 'expiring_soon', 'Expiring Soon'
        EXPIRED = 'expired', 'Expired'

    product = models.OneToOneField(
        Product,
        on_delete=models.CASCADE,
        related_name='warranty',
    )
    duration_months = models.PositiveIntegerField(
        default=12,
        validators=[MinValueValidator(0), MaxValueValidator(240)],
        help_text='Warranty duration in months.',
    )
    start_date = models.DateField(verbose_name='Warranty start date')
    expiry_date = models.DateField(verbose_name='Warranty expiry date', blank=True)
    warranty_provider = models.CharField(
        max_length=120,
        blank=True,
        help_text='Manufacturer, brand service center, or extended warranty provider.',
    )
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Warranty'
        verbose_name_plural = 'Warranties'
        ordering = ['expiry_date']
        indexes = [
            models.Index(fields=['expiry_date']),
        ]

    def __str__(self):
        return f'Warranty for {self.product.name} (expires {self.expiry_date})'

    @staticmethod
    def calculate_expiry_date(start_date: date, duration_months: int) -> date:
        """Compute expiry date by adding calendar months to start_date."""
        return start_date + relativedelta(months=int(duration_months))

    def clean(self):
        super().clean()
        if self.start_date and self.expiry_date is None and self.duration_months is not None:
            self.expiry_date = self.calculate_expiry_date(self.start_date, self.duration_months)
        if self.start_date and self.expiry_date and self.expiry_date < self.start_date:
            raise ValidationError(
                {'expiry_date': 'Warranty expiry date cannot be earlier than the start date.'}
            )

    def save(self, *args, **kwargs):
        if self.start_date and not self.expiry_date and self.duration_months is not None:
            self.expiry_date = self.calculate_expiry_date(self.start_date, self.duration_months)
        super().save(*args, **kwargs)

    def get_days_remaining(self, reference_date: date | None = None) -> int:
        ref = reference_date or timezone.localdate()
        return (self.expiry_date - ref).days

    @property
    def days_remaining(self) -> int:
        return self.get_days_remaining()

    def get_status(self, reference_date: date | None = None) -> str:
        remaining = self.get_days_remaining(reference_date)
        if remaining < 0:
            return self.Status.EXPIRED
        if remaining <= self.EXPIRING_SOON_DAYS:
            return self.Status.EXPIRING_SOON
        return self.Status.ACTIVE

    @property
    def status(self) -> str:
        return self.get_status()

    @property
    def status_label(self) -> str:
        return self.Status(self.status).label

    @property
    def status_badge_class(self) -> str:
        return {
            self.Status.ACTIVE: 'success',
            self.Status.EXPIRING_SOON: 'warning',
            self.Status.EXPIRED: 'danger',
        }[self.status]

    @property
    def is_expired(self) -> bool:
        return self.days_remaining < 0

    @property
    def is_expiring_soon(self) -> bool:
        return 0 <= self.days_remaining <= self.EXPIRING_SOON_DAYS

    @property
    def is_active_valid(self) -> bool:
        """True whenever warranty has not expired (Active or Expiring Soon)."""
        return self.days_remaining >= 0

    @property
    def elapsed_percent(self) -> int:
        """Percentage of warranty duration elapsed (0-100) for UI progress bars."""
        total_days = (self.expiry_date - self.start_date).days
        if total_days <= 0:
            return 100
        elapsed = (timezone.localdate() - self.start_date).days
        pct = round((elapsed / total_days) * 100)
        return max(0, min(100, pct))
