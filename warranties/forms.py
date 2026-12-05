"""Forms for creating and updating product warranties."""

from django import forms
from django.utils import timezone

from .models import Warranty


class WarrantyForm(forms.ModelForm):
    """Form handling warranty duration, start date, and auto/manual expiry date."""

    expiry_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
        help_text='Automatically calculated from start date + duration unless overridden.',
    )

    class Meta:
        model = Warranty
        fields = (
            'duration_months',
            'start_date',
            'expiry_date',
            'warranty_provider',
            'notes',
        )
        widgets = {
            'duration_months': forms.NumberInput(
                attrs={'class': 'form-control', 'min': 0, 'max': 240}
            ),
            'start_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'warranty_provider': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'e.g., AppleCare, Samsung Care+, Manufacturer',
                }
            ),
            'notes': forms.Textarea(
                attrs={
                    'class': 'form-control',
                    'rows': 3,
                    'placeholder': 'Terms, service center info, or claim notes...',
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.instance.pk and not self.initial.get('start_date'):
            self.fields['start_date'].initial = timezone.localdate()

    def clean(self):
        cleaned_data = super().clean()
        start_date = cleaned_data.get('start_date')
        duration_months = cleaned_data.get('duration_months')
        expiry_date = cleaned_data.get('expiry_date')

        if start_date and expiry_date is None and duration_months is not None:
            expiry_date = Warranty.calculate_expiry_date(start_date, duration_months)
            cleaned_data['expiry_date'] = expiry_date

        if start_date and expiry_date and expiry_date < start_date:
            self.add_error(
                'expiry_date',
                'Warranty expiry date cannot be earlier than the warranty start date.',
            )

        return cleaned_data
