"""Views for listing and updating warranties."""

from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from reminders.services import sync_warranty_reminder

from .forms import WarrantyForm
from .models import Warranty


@login_required
def warranty_list_view(request):
    """Display all warranties owned by the user with status filtering and search."""
    today = timezone.localdate()
    soon_cutoff = today + timedelta(days=Warranty.EXPIRING_SOON_DAYS)

    base_qs = Warranty.objects.select_related('product').filter(product__user=request.user)

    status_filter = request.GET.get('status', '').strip()
    search_query = request.GET.get('q', '').strip()

    warranties = base_qs
    if search_query:
        warranties = warranties.filter(
            Q(product__name__icontains=search_query)
            | Q(product__brand__icontains=search_query)
            | Q(warranty_provider__icontains=search_query)
        )

    if status_filter == Warranty.Status.ACTIVE:
        warranties = warranties.filter(expiry_date__gt=soon_cutoff)
    elif status_filter == Warranty.Status.EXPIRING_SOON:
        warranties = warranties.filter(expiry_date__gte=today, expiry_date__lte=soon_cutoff)
    elif status_filter == Warranty.Status.EXPIRED:
        warranties = warranties.filter(expiry_date__lt=today)

    counts = {
        'total': base_qs.count(),
        'active': base_qs.filter(expiry_date__gt=soon_cutoff).count(),
        'expiring_soon': base_qs.filter(
            expiry_date__gte=today, expiry_date__lte=soon_cutoff
        ).count(),
        'expired': base_qs.filter(expiry_date__lt=today).count(),
    }

    return render(
        request,
        'warranties/warranty_list.html',
        {
            'warranties': warranties.order_by('expiry_date'),
            'status_filter': status_filter,
            'search_query': search_query,
            'counts': counts,
        },
    )


@login_required
def warranty_update_view(request, pk):
    """Update or extend an existing warranty owned by the current user."""
    warranty = get_object_or_404(
        Warranty.objects.select_related('product'),
        pk=pk,
        product__user=request.user,
    )

    if request.method == 'POST':
        form = WarrantyForm(request.POST, instance=warranty)
        if form.is_valid():
            updated = form.save()
            sync_warranty_reminder(updated, send_emails=False)
            messages.success(
                request,
                f'Warranty details for "{warranty.product.name}" have been updated.',
            )
            return redirect('products:product_detail', pk=warranty.product.pk)
    else:
        form = WarrantyForm(instance=warranty)

    return render(
        request,
        'warranties/warranty_form.html',
        {
            'form': form,
            'warranty': warranty,
            'product': warranty.product,
        },
    )
