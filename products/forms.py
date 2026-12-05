"""Forms for adding and editing products."""

from django import forms
from django.utils import timezone

from .models import Product
from .widgets import PrivateClearableFileInput


class ProductForm(forms.ModelForm):
    """Form for creating and updating a user's purchased product."""

    class Meta:
        model = Product
        fields = (
            'name',
            'brand',
            'category',
            'model_number',
            'serial_number',
            'purchase_date',
            'purchase_price',
            'store_name',
            'description',
            'product_image',
            'invoice_file',
            'warranty_card_file',
        )
        widgets = {
            'name': forms.TextInput(
                attrs={'class': 'form-control', 'placeholder': 'e.g., MacBook Pro 14-inch'}
            ),
            'brand': forms.TextInput(
                attrs={'class': 'form-control', 'placeholder': 'e.g., Apple, Samsung, LG'}
            ),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'model_number': forms.TextInput(
                attrs={'class': 'form-control', 'placeholder': 'e.g., A2918'}
            ),
            'serial_number': forms.TextInput(
                attrs={'class': 'form-control', 'placeholder': 'e.g., C02XYZ12345'}
            ),
            'purchase_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'purchase_price': forms.NumberInput(
                attrs={'class': 'form-control', 'step': '0.01', 'min': '0', 'placeholder': '0.00'}
            ),
            'store_name': forms.TextInput(
                attrs={'class': 'form-control', 'placeholder': 'e.g., Amazon, Flipkart, Croma'}
            ),
            'description': forms.Textarea(
                attrs={
                    'class': 'form-control',
                    'rows': 3,
                    'placeholder': 'Key specs, color, accessories, or purchase notes...',
                }
            ),
            'product_image': PrivateClearableFileInput(
                attrs={'class': 'form-control', 'accept': '.jpg,.jpeg,.png,.webp'}
            ),
            'invoice_file': PrivateClearableFileInput(
                attrs={'class': 'form-control', 'accept': '.pdf,.jpg,.jpeg,.png,.webp'}
            ),
            'warranty_card_file': PrivateClearableFileInput(
                attrs={'class': 'form-control', 'accept': '.pdf,.jpg,.jpeg,.png,.webp'}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.instance.pk and not self.initial.get('purchase_date'):
            self.fields['purchase_date'].initial = timezone.localdate()
