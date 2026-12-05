"""Views for dashboard, product CRUD, search/filtering, and private document serving."""

import mimetypes
import os
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.text import slugify

from reminders.models import ReminderNotification
from reminders.services import sync_user_reminders, sync_warranty_reminder
from warranties.forms import WarrantyForm
from warranties.models import Warranty

from .forms import ProductForm
from .models import Product


def _filter_products_queryset(queryset, search_query: str, category: str, status: str):
    """Apply search, category, and warranty status filters consistently."""
    today = timezone.localdate()
    soon_cutoff = today + timedelta(days=Warranty.EXPIRING_SOON_DAYS)

    if search_query:
        queryset = queryset.filter(
            Q(name__icontains=search_query)
            | Q(brand__icontains=search_query)
            | Q(model_number__icontains=search_query)
            | Q(serial_number__icontains=search_query)
            | Q(store_name__icontains=search_query)
        )

    if category:
        queryset = queryset.filter(category=category)

    if status == Warranty.Status.ACTIVE:
        queryset = queryset.filter(warranty__expiry_date__gt=soon_cutoff)
    elif status == Warranty.Status.EXPIRING_SOON:
        queryset = queryset.filter(
            warranty__expiry_date__gte=today,
            warranty__expiry_date__lte=soon_cutoff,
        )
    elif status == Warranty.Status.EXPIRED:
        queryset = queryset.filter(warranty__expiry_date__lt=today)

    return queryset


@login_required
def dashboard_view(request):
    """Main dashboard with warranty KPIs, charts, category breakdown, and reminders."""
    sync_user_reminders(request.user)

    today = timezone.localdate()
    soon_cutoff = today + timedelta(days=Warranty.EXPIRING_SOON_DAYS)

    user_products = Product.objects.select_related('warranty').filter(user=request.user)

    total_products = user_products.count()
    active_warranties = user_products.filter(warranty__expiry_date__gt=soon_cutoff).count()
    expiring_soon_warranties = user_products.filter(
        warranty__expiry_date__gte=today,
        warranty__expiry_date__lte=soon_cutoff,
    ).count()
    expired_warranties = user_products.filter(warranty__expiry_date__lt=today).count()

    # Dashboard search and filters
    search_query = request.GET.get('q', '').strip()
    category_filter = request.GET.get('category', '').strip()
    status_filter = request.GET.get('status', '').strip()

    filtered_products = _filter_products_queryset(
        user_products,
        search_query=search_query,
        category=category_filter,
        status=status_filter,
    )

    recent_products = filtered_products.order_by('-created_at')[:6]

    upcoming_expirations = (
        user_products.filter(warranty__expiry_date__gte=today)
        .order_by('warranty__expiry_date')[:6]
    )

    # Category summary across all user products
    category_label_map = dict(Product.Category.choices)
    raw_categories = (
        user_products.values('category')
        .annotate(count=Count('id'))
        .order_by('-count', 'category')
    )
    category_summary = []
    for item in raw_categories:
        cat_key = item['category']
        count = item['count']
        pct = round((count / total_products) * 100) if total_products else 0
        category_summary.append(
            {
                'key': cat_key,
                'label': category_label_map.get(cat_key, cat_key),
                'count': count,
                'percent': pct,
            }
        )

    unread_reminders = (
        ReminderNotification.objects.select_related('product', 'warranty')
        .filter(user=request.user)
        .exclude(status=ReminderNotification.Status.DISMISSED)
        .order_by('target_expiry_date', '-created_at')[:5]
    )

    context = {
        'total_products': total_products,
        'active_warranties': active_warranties,
        'expiring_soon_warranties': expiring_soon_warranties,
        'expired_warranties': expired_warranties,
        'non_expired_warranties': active_warranties + expiring_soon_warranties,
        'recent_products': recent_products,
        'upcoming_expirations': upcoming_expirations,
        'category_summary': category_summary,
        'unread_reminders': unread_reminders,
        'categories': Product.Category.choices,
        'status_choices': Warranty.Status.choices,
        'search_query': search_query,
        'category_filter': category_filter,
        'status_filter': status_filter,
        'has_active_filters': bool(search_query or category_filter or status_filter),
        'chart_status_data': [active_warranties, expiring_soon_warranties, expired_warranties],
        'chart_category_labels': [c['label'] for c in category_summary],
        'chart_category_counts': [c['count'] for c in category_summary],
    }
    return render(request, 'dashboard/index.html', context)


@login_required
def product_list_view(request):
    """List user's products with search, category, status filter, sorting, and pagination."""
    user_products = Product.objects.select_related('warranty').filter(user=request.user)

    search_query = request.GET.get('q', '').strip()
    category_filter = request.GET.get('category', '').strip()
    status_filter = request.GET.get('status', '').strip()
    sort_by = request.GET.get('sort', 'newest').strip()

    products_qs = _filter_products_queryset(
        user_products,
        search_query=search_query,
        category=category_filter,
        status=status_filter,
    )

    sort_map = {
        'newest': '-created_at',
        'oldest': 'created_at',
        'expiry_asc': 'warranty__expiry_date',
        'expiry_desc': '-warranty__expiry_date',
        'name': 'name',
    }
    products_qs = products_qs.order_by(sort_map.get(sort_by, '-created_at'))

    paginator = Paginator(products_qs, 12)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(
        request,
        'products/product_list.html',
        {
            'page_obj': page_obj,
            'products': page_obj.object_list,
            'total_filtered': products_qs.count(),
            'categories': Product.Category.choices,
            'status_choices': Warranty.Status.choices,
            'search_query': search_query,
            'category_filter': category_filter,
            'status_filter': status_filter,
            'sort_by': sort_by,
        },
    )


@login_required
def product_detail_view(request, pk):
    """Display complete product, warranty, document, and reminder details."""
    product = get_object_or_404(
        Product.objects.select_related('warranty'),
        pk=pk,
        user=request.user,
    )
    warranty = getattr(product, 'warranty', None)
    if warranty is not None:
        sync_warranty_reminder(warranty, send_emails=False)

    product_reminders = (
        ReminderNotification.objects.filter(user=request.user, product=product)
        .exclude(status=ReminderNotification.Status.DISMISSED)
        .order_by('-created_at')
    )

    return render(
        request,
        'products/product_detail.html',
        {
            'product': product,
            'warranty': warranty,
            'product_reminders': product_reminders,
        },
    )


@login_required
def product_create_view(request):
    """Add a new product together with its warranty details."""
    if request.method == 'POST':
        product_form = ProductForm(request.POST, request.FILES)
        warranty_form = WarrantyForm(request.POST)
        if product_form.is_valid() and warranty_form.is_valid():
            with transaction.atomic():
                product = product_form.save(commit=False)
                product.user = request.user
                product.save()

                warranty = warranty_form.save(commit=False)
                warranty.product = product
                warranty.save()

                sync_warranty_reminder(warranty, send_emails=False)

            messages.success(request, f'"{product.name}" has been added to your products.')
            return redirect('products:product_detail', pk=product.pk)
    else:
        product_form = ProductForm()
        warranty_form = WarrantyForm()

    return render(
        request,
        'products/product_form.html',
        {
            'product_form': product_form,
            'warranty_form': warranty_form,
            'is_edit': False,
        },
    )


@login_required
def product_update_view(request, pk):
    """Edit an existing product and its warranty owned by the current user."""
    product = get_object_or_404(Product, pk=pk, user=request.user)
    warranty, _ = Warranty.objects.get_or_create(
        product=product,
        defaults={
            'duration_months': 12,
            'start_date': product.purchase_date,
            'expiry_date': Warranty.calculate_expiry_date(product.purchase_date, 12),
        },
    )

    old_files = {
        'product_image': product.product_image.name if product.product_image else '',
        'invoice_file': product.invoice_file.name if product.invoice_file else '',
        'warranty_card_file': product.warranty_card_file.name if product.warranty_card_file else '',
    }

    if request.method == 'POST':
        product_form = ProductForm(request.POST, request.FILES, instance=product)
        warranty_form = WarrantyForm(request.POST, instance=warranty)
        if product_form.is_valid() and warranty_form.is_valid():
            with transaction.atomic():
                updated_product = product_form.save()
                updated_warranty = warranty_form.save()
                sync_warranty_reminder(updated_warranty, send_emails=False)

            for field_name, old_name in old_files.items():
                current_field = getattr(updated_product, field_name)
                current_name = current_field.name if current_field else ''
                if old_name and old_name != current_name:
                    updated_product._meta.get_field(field_name).storage.delete(old_name)

            messages.success(request, f'"{updated_product.name}" has been updated.')
            return redirect('products:product_detail', pk=updated_product.pk)
    else:
        product_form = ProductForm(instance=product)
        warranty_form = WarrantyForm(instance=warranty)

    return render(
        request,
        'products/product_form.html',
        {
            'product_form': product_form,
            'warranty_form': warranty_form,
            'product': product,
            'is_edit': True,
        },
    )


@login_required
def product_delete_view(request, pk):
    """Confirm and delete a product owned by the current user."""
    product = get_object_or_404(Product, pk=pk, user=request.user)

    if request.method == 'POST':
        product_name = product.name
        product.delete_stored_files()
        product.delete()
        messages.success(request, f'"{product_name}" and its documents have been deleted.')
        return redirect('products:product_list')

    return render(
        request,
        'products/product_confirm_delete.html',
        {'product': product},
    )


@login_required
def serve_product_file_view(request, pk, doc_type):
    """Serve uploaded product images, invoices, and warranty cards privately to the owner."""
    product = get_object_or_404(Product, pk=pk, user=request.user)

    field_map = {
        'image': product.product_image,
        'invoice': product.invoice_file,
        'warranty_card': product.warranty_card_file,
    }
    if doc_type not in field_map:
        raise Http404('Unknown document type.')

    file_field = field_map[doc_type]
    if not file_field or not file_field.name:
        raise Http404('Requested document does not exist.')

    file_path = file_field.path
    if not os.path.isfile(file_path):
        raise Http404('Requested file is missing on disk.')

    content_type, _ = mimetypes.guess_type(file_path)
    as_attachment = request.GET.get('download') == '1'
    ext = os.path.splitext(file_path)[1].lower()
    safe_base = slugify(product.name) or f'product-{product.pk}'
    download_filename = f'{safe_base}_{doc_type}{ext}'

    return FileResponse(
        open(file_path, 'rb'),
        as_attachment=as_attachment,
        filename=download_filename,
        content_type=content_type or 'application/octet-stream',
    )
