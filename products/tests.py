"""Tests for product CRUD, upload validation, search/filtering, and user isolation."""

import io
import shutil
import tempfile
from datetime import date, timedelta

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from warranties.models import Warranty

from .models import Product


def _create_test_image_bytes() -> bytes:
    buffer = io.BytesIO()
    img = Image.new('RGB', (40, 40), color=(37, 99, 235))
    img.save(buffer, format='PNG')
    return buffer.getvalue()


class ProductManagementTests(TestCase):
    def setUp(self):
        self.media_dir = tempfile.mkdtemp()
        self.override = override_settings(MEDIA_ROOT=self.media_dir)
        self.override.enable()

        self.user_a = User.objects.create_user(
            username='alice',
            email='alice@example.com',
            password='Password#123',
        )
        self.user_b = User.objects.create_user(
            username='bob',
            email='bob@example.com',
            password='Password#123',
        )
        self.client.force_login(self.user_a)

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.media_dir, ignore_errors=True)

    def test_create_product_with_auto_expiry_and_documents(self):
        img_file = SimpleUploadedFile('laptop.png', _create_test_image_bytes(), content_type='image/png')
        pdf_file = SimpleUploadedFile('invoice.pdf', b'%PDF-1.4\n%test invoice', content_type='application/pdf')

        response = self.client.post(
            reverse('products:product_create'),
            {
                'name': 'ThinkPad X1',
                'brand': 'Lenovo',
                'category': Product.Category.LAPTOP,
                'model_number': 'X1G11',
                'serial_number': 'SN-9988',
                'purchase_date': '2026-01-15',
                'purchase_price': '125000.00',
                'store_name': 'Lenovo Store',
                'description': 'Work laptop',
                'product_image': img_file,
                'invoice_file': pdf_file,
                'duration_months': 12,
                'start_date': '2026-01-15',
                'expiry_date': '',  # Expect auto-calculation
                'warranty_provider': 'Lenovo Premier',
            },
        )
        product = Product.objects.get(name='ThinkPad X1')
        self.assertRedirects(response, reverse('products:product_detail', args=[product.pk]))
        self.assertEqual(product.user, self.user_a)
        self.assertEqual(product.warranty.expiry_date, date(2027, 1, 15))
        self.assertTrue(bool(product.product_image))
        self.assertTrue(bool(product.invoice_file))

        # Owner can download invoice
        dl_resp = self.client.get(
            reverse('products:serve_file', args=[product.pk, 'invoice']) + '?download=1'
        )
        self.assertEqual(dl_resp.status_code, 200)
        dl_resp.close()

        # Edit form renders private links without broken /media/ links
        edit_get_resp = self.client.get(reverse('products:product_update', args=[product.pk]))
        self.assertEqual(edit_get_resp.status_code, 200)
        self.assertContains(edit_get_resp, 'File currently uploaded')
        self.assertNotContains(edit_get_resp, 'href="/media/')

    def test_edit_and_delete_product(self):
        product = Product.objects.create(
            user=self.user_a,
            name='Pixel 9',
            brand='Google',
            category=Product.Category.MOBILE_PHONE,
            purchase_date=date(2026, 2, 1),
        )
        Warranty.objects.create(
            product=product,
            duration_months=12,
            start_date=date(2026, 2, 1),
            expiry_date=date(2027, 2, 1),
        )

        # Edit
        edit_resp = self.client.post(
            reverse('products:product_update', args=[product.pk]),
            {
                'name': 'Pixel 9 Pro',
                'brand': 'Google',
                'category': Product.Category.MOBILE_PHONE,
                'purchase_date': '2026-02-01',
                'duration_months': 24,
                'start_date': '2026-02-01',
                'expiry_date': '2028-02-01',
            },
        )
        self.assertRedirects(edit_resp, reverse('products:product_detail', args=[product.pk]))
        product.refresh_from_db()
        self.assertEqual(product.name, 'Pixel 9 Pro')
        self.assertEqual(product.warranty.duration_months, 24)

        # Delete confirmation page & deletion
        confirm_resp = self.client.get(reverse('products:product_delete', args=[product.pk]))
        self.assertEqual(confirm_resp.status_code, 200)

        delete_resp = self.client.post(reverse('products:product_delete', args=[product.pk]))
        self.assertRedirects(delete_resp, reverse('products:product_list'))
        self.assertFalse(Product.objects.filter(pk=product.pk).exists())

    def test_invalid_document_upload_rejected(self):
        bad_pdf = SimpleUploadedFile('malware.pdf', b'MZ_NOT_A_PDF', content_type='application/pdf')
        resp = self.client.post(
            reverse('products:product_create'),
            {
                'name': 'Smart TV',
                'brand': 'Sony',
                'category': Product.Category.TELEVISION,
                'purchase_date': '2026-03-01',
                'invoice_file': bad_pdf,
                'duration_months': 12,
                'start_date': '2026-03-01',
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(Product.objects.filter(name='Smart TV').exists())

    def test_user_data_isolation_across_views_and_files(self):
        img_file = SimpleUploadedFile('secret.png', _create_test_image_bytes(), content_type='image/png')
        alice_product = Product.objects.create(
            user=self.user_a,
            name='Alice Refrigerator',
            brand='LG',
            category=Product.Category.REFRIGERATOR,
            purchase_date=timezone.localdate() - timedelta(days=30),
            product_image=img_file,
        )
        Warranty.objects.create(
            product=alice_product,
            duration_months=12,
            start_date=alice_product.purchase_date,
        )

        # Switch to User B
        self.client.force_login(self.user_b)

        list_resp = self.client.get(reverse('products:product_list'))
        self.assertNotContains(list_resp, 'Alice Refrigerator')

        self.assertEqual(
            self.client.get(reverse('products:product_detail', args=[alice_product.pk])).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(reverse('products:product_update', args=[alice_product.pk])).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(reverse('products:product_delete', args=[alice_product.pk])).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(
                reverse('products:serve_file', args=[alice_product.pk, 'image'])
            ).status_code,
            404,
        )

    def test_dashboard_kpis_search_filter_and_warranty_views(self):
        today = timezone.localdate()

        # 1 Active (>30d), 1 Expiring Soon (10d), 1 Expired (-5d)
        p_active = Product.objects.create(
            user=self.user_a,
            name='MacBook Pro',
            brand='Apple',
            category=Product.Category.LAPTOP,
            purchase_date=today - timedelta(days=30),
        )
        Warranty.objects.create(
            product=p_active,
            duration_months=12,
            start_date=p_active.purchase_date,
            expiry_date=today + timedelta(days=120),
        )

        p_soon = Product.objects.create(
            user=self.user_a,
            name='Galaxy S24',
            brand='Samsung',
            category=Product.Category.MOBILE_PHONE,
            purchase_date=today - timedelta(days=355),
        )
        Warranty.objects.create(
            product=p_soon,
            duration_months=12,
            start_date=p_soon.purchase_date,
            expiry_date=today + timedelta(days=10),
        )

        p_expired = Product.objects.create(
            user=self.user_a,
            name='Old Microwave',
            brand='IFB',
            category=Product.Category.HOME_APPLIANCES,
            purchase_date=today - timedelta(days=400),
        )
        w_expired = Warranty.objects.create(
            product=p_expired,
            duration_months=12,
            start_date=p_expired.purchase_date,
            expiry_date=today - timedelta(days=5),
        )

        dash_resp = self.client.get(reverse('products:dashboard'))
        self.assertEqual(dash_resp.status_code, 200)
        self.assertEqual(dash_resp.context['total_products'], 3)
        self.assertEqual(dash_resp.context['active_warranties'], 1)
        self.assertEqual(dash_resp.context['expiring_soon_warranties'], 1)
        self.assertEqual(dash_resp.context['expired_warranties'], 1)
        self.assertContains(dash_resp, 'MacBook Pro')
        self.assertContains(dash_resp, 'Galaxy S24')

        # Product list search & category/status filters
        filtered_resp = self.client.get(
            reverse('products:product_list'),
            {'q': 'Galaxy', 'category': Product.Category.MOBILE_PHONE, 'status': 'expiring_soon'},
        )
        self.assertEqual(filtered_resp.status_code, 200)
        self.assertContains(filtered_resp, 'Galaxy S24')
        self.assertNotContains(filtered_resp, 'MacBook Pro')

        # Warranties list & update view
        w_list_resp = self.client.get(reverse('warranties:warranty_list'))
        self.assertEqual(w_list_resp.status_code, 200)
        self.assertContains(w_list_resp, 'Old Microwave')

        w_edit_resp = self.client.post(
            reverse('warranties:warranty_update', args=[w_expired.pk]),
            {
                'duration_months': 24,
                'start_date': p_expired.purchase_date.isoformat(),
                'expiry_date': (today + timedelta(days=200)).isoformat(),
                'warranty_provider': 'Extended Care',
                'notes': 'Renewed warranty',
            },
        )
        self.assertRedirects(w_edit_resp, reverse('products:product_detail', args=[p_expired.pk]))
        w_expired.refresh_from_db()
        self.assertEqual(w_expired.status, Warranty.Status.ACTIVE)
