"""Tests for warranty expiry date and status calculations."""

from datetime import date, timedelta

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from products.models import Product

from .models import Warranty


class WarrantyCalculationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='warranty_user',
            email='w@example.com',
            password='Password#123',
        )
        self.product = Product.objects.create(
            user=self.user,
            name='Washing Machine',
            brand='Bosch',
            category=Product.Category.WASHING_MACHINE,
            purchase_date=date(2026, 1, 31),
        )

    def test_calculate_expiry_date_handles_month_lengths(self):
        # Jan 31 + 1 month should clamp to Feb 28 (non-leap 2026)
        self.assertEqual(Warranty.calculate_expiry_date(date(2026, 1, 31), 1), date(2026, 2, 28))
        # Leap year 2024: Jan 31 + 1 month -> Feb 29
        self.assertEqual(Warranty.calculate_expiry_date(date(2024, 1, 31), 1), date(2024, 2, 29))
        # 24 months
        self.assertEqual(Warranty.calculate_expiry_date(date(2025, 5, 10), 24), date(2027, 5, 10))

    def test_warranty_status_active_expiring_soon_and_expired(self):
        today = timezone.localdate()

        active_w = Warranty.objects.create(
            product=self.product,
            duration_months=12,
            start_date=today - timedelta(days=100),
            expiry_date=today + timedelta(days=60),
        )
        self.assertEqual(active_w.status, Warranty.Status.ACTIVE)

        active_w.expiry_date = today + timedelta(days=15)
        active_w.save()
        self.assertEqual(active_w.status, Warranty.Status.EXPIRING_SOON)

        active_w.expiry_date = today - timedelta(days=1)
        active_w.save()
        self.assertEqual(active_w.status, Warranty.Status.EXPIRED)

    def test_expiry_before_start_date_raises_validation_error(self):
        warranty = Warranty(
            product=self.product,
            duration_months=12,
            start_date=date(2026, 6, 1),
            expiry_date=date(2026, 5, 1),
        )
        with self.assertRaises(ValidationError):
            warranty.full_clean()
