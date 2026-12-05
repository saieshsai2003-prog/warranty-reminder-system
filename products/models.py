"""Product model and secure upload path helpers."""

import os
import uuid
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from django.db import models

from .validators import validate_document_file, validate_image_file


def validate_product_image(uploaded_file):
    validate_image_file(uploaded_file, max_mb=5)


def validate_product_document(uploaded_file):
    validate_document_file(uploaded_file, max_mb=10)


def _build_upload_path(instance, filename, subfolder: str) -> str:
    ext = os.path.splitext(filename)[1].lower()
    user_part = f'user_{instance.user_id}' if instance.user_id else 'user_unknown'
    return f'uploads/{user_part}/products/{subfolder}/{uuid.uuid4().hex}{ext}'


def product_image_upload_path(instance, filename):
    return _build_upload_path(instance, filename, 'images')


def invoice_upload_path(instance, filename):
    return _build_upload_path(instance, filename, 'invoices')


def warranty_card_upload_path(instance, filename):
    return _build_upload_path(instance, filename, 'warranty_cards')


class Product(models.Model):
    """Represents a purchased product owned by a user."""

    class Category(models.TextChoices):
        LAPTOP = 'laptop', 'Laptop'
        MOBILE_PHONE = 'mobile_phone', 'Mobile phone'
        TELEVISION = 'television', 'Television'
        REFRIGERATOR = 'refrigerator', 'Refrigerator'
        WASHING_MACHINE = 'washing_machine', 'Washing machine'
        ELECTRONICS = 'electronics', 'Electronics'
        HOME_APPLIANCES = 'home_appliances', 'Home appliances'
        OTHER = 'other', 'Other'

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='products',
    )
    name = models.CharField(max_length=180)
    brand = models.CharField(max_length=120)
    category = models.CharField(
        max_length=40,
        choices=Category.choices,
        default=Category.ELECTRONICS,
    )
    model_number = models.CharField(max_length=120, blank=True)
    serial_number = models.CharField(max_length=120, blank=True)
    purchase_date = models.DateField()
    purchase_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    store_name = models.CharField(
        max_length=150,
        blank=True,
        verbose_name='Store or seller name',
    )
    description = models.TextField(blank=True)

    product_image = models.ImageField(
        upload_to=product_image_upload_path,
        blank=True,
        null=True,
        validators=[validate_product_image],
    )
    invoice_file = models.FileField(
        upload_to=invoice_upload_path,
        blank=True,
        null=True,
        validators=[validate_product_document],
        verbose_name='Invoice or purchase bill',
    )
    warranty_card_file = models.FileField(
        upload_to=warranty_card_upload_path,
        blank=True,
        null=True,
        validators=[validate_product_document],
        verbose_name='Warranty card',
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'category']),
            models.Index(fields=['user', 'purchase_date']),
        ]

    def __str__(self):
        return f'{self.name} ({self.brand})'

    def delete_stored_files(self):
        """Safely remove uploaded files from disk when the product is deleted."""
        for field_name in ('product_image', 'invoice_file', 'warranty_card_file'):
            field_file = getattr(self, field_name)
            if field_file and field_file.name:
                field_file.delete(save=False)

    @property
    def invoice_is_pdf(self) -> bool:
        return bool(self.invoice_file and self.invoice_file.name.lower().endswith('.pdf'))

    @property
    def warranty_card_is_pdf(self) -> bool:
        return bool(
            self.warranty_card_file and self.warranty_card_file.name.lower().endswith('.pdf')
        )
