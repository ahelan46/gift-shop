from datetime import date, timedelta
from decimal import Decimal
import hashlib
import hmac
import json
from unittest.mock import MagicMock, patch
from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from customer.models import Category, Coupon, Item, Order, Product, SubProduct


class DecoupledApiTests(TestCase):
    """End-to-end tests for the decoupled backend API, CORS, token auth, and frontend integration."""

    def setUp(self):
        self.staff = User.objects.create_user(username='api_mgr', password='secret', is_staff=True)
        self.cat = Category.objects.create(name='Hampers', slug='hampers')
        self.prod = Product.objects.create(
            category=self.cat,
            name='Royal Gift Box',
            slug='royal-gift-box',
            description='Curated gift hamper',
            price=Decimal('600.00'),
            stock=8,
            item_limit=3,
            is_available=True,
        )
        self.sp = SubProduct.objects.create(
            product=self.prod,
            name='Bloom pen',
            price=Decimal('50.00'),
            stock=6,
        )
        self.item = Item.objects.create(
            category=self.cat,
            name='Silk Ribbon',
            slug='silk-ribbon',
            cost_price=Decimal('30.00'),
            stock=10,
        )

    def test_cors_preflight_and_headers(self):
        resp = self.client.options(
            reverse('api:bootstrap'),
            HTTP_ORIGIN='http://127.0.0.1:5500',
        )
        self.assertEqual(resp.status_code, 204)
        self.assertEqual(resp['Access-Control-Allow-Origin'], 'http://127.0.0.1:5500')
        self.assertEqual(resp['Access-Control-Allow-Credentials'], 'true')

        get_resp = self.client.get(
            reverse('api:health'),
            HTTP_ORIGIN='http://localhost:5500',
        )
        self.assertEqual(get_resp.status_code, 200)
        self.assertTrue(get_resp.json()['ok'])
        self.assertEqual(get_resp['Access-Control-Allow-Origin'], 'http://localhost:5500')

        vercel_resp = self.client.get(
            reverse('api:health'),
            HTTP_ORIGIN='https://kavs-gift-studio.vercel.app',
        )
        self.assertEqual(vercel_resp.status_code, 200)
        self.assertEqual(vercel_resp['Access-Control-Allow-Origin'], 'https://kavs-gift-studio.vercel.app')

    def test_customer_auth_guest_cart_merge_box_builder_and_product_detail(self):
        # Product detail API returns both standalone Items and SubProducts
        detail = self.client.get(reverse('api:product_detail', args=[self.prod.slug]))
        self.assertEqual(detail.status_code, 200)
        names = {x['name'] for x in detail.json()['available_items']}
        self.assertEqual(names, {'Bloom pen', 'Silk Ribbon'})

        # Guest adds item to cart using X-Guest-Cart-Id
        guest_id = 'guest_test_abc123'
        add_resp = self.client.post(
            reverse('api:cart_add', args=[self.prod.id]),
            data=json.dumps({'quantity': 1, 'addons': [f'item-{self.item.id}', f'sp-{self.sp.id}']}),
            content_type='application/json',
            HTTP_X_GUEST_CART_ID=guest_id,
        )
        self.assertEqual(add_resp.status_code, 200)
        self.assertEqual(add_resp.json()['cart_count'], 1)

        # Register customer using API and ensure guest cart merges
        reg = self.client.post(
            reverse('api:auth_register'),
            data=json.dumps({
                'username': 'decoupled_buyer',
                'email': 'buyer@example.com',
                'password': 'password123',
                'first_name': 'Priya',
            }),
            content_type='application/json',
            HTTP_X_GUEST_CART_ID=guest_id,
        )
        self.assertEqual(reg.status_code, 201)
        token = reg.json()['token']
        self.assertEqual(reg.json()['cart_count'], 1)

        # Token-authenticated cart fetch works without relying on cookies
        self.client.logout()
        cart_resp = self.client.get(
            reverse('api:cart'),
            HTTP_AUTHORIZATION=f'Bearer {token}',
        )
        self.assertEqual(cart_resp.status_code, 200)
        self.assertEqual(len(cart_resp.json()['items']), 1)

        # Box builder enforces item_limit
        over_limit = self.client.post(
            reverse('api:box_builder_add'),
            data=json.dumps({
                'category_slug': self.cat.slug,
                'parent_product_id': self.prod.id,
                'items': [{'item_id': self.item.id, 'quantity': 4}],
            }),
            content_type='application/json',
            HTTP_AUTHORIZATION=f'Bearer {token}',
        )
        self.assertEqual(over_limit.status_code, 400)

    @override_settings(RAZORPAY_KEY_ID='rzp_test_api', RAZORPAY_KEY_SECRET='rzp_secret_api')
    def test_api_razorpay_checkout_flow(self):
        reg = self.client.post(
            reverse('api:auth_register'),
            data=json.dumps({'username': 'rzp_api_user', 'password': 'password123'}),
            content_type='application/json',
        )
        token = reg.json()['token']
        self.client.logout()

        # Product price updated by SubProduct signal to 50.00; 50 + 80 shipping = 130.00 (13000 paise)
        self.client.post(
            reverse('api:cart_add', args=[self.prod.id]),
            data=json.dumps({'quantity': 1}),
            content_type='application/json',
            HTTP_AUTHORIZATION=f'Bearer {token}',
        )

        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps({
            'id': 'order_api_rzp_1', 'amount': 13000, 'currency': 'INR'
        }).encode('utf-8')
        mock_resp.__enter__.return_value = mock_resp
        mock_resp.__exit__.return_value = False

        with patch('urllib.request.urlopen', return_value=mock_resp):
            create_res = self.client.post(
                reverse('api:checkout_razorpay_create'),
                data=json.dumps({
                    'full_name': 'Kaviya',
                    'phone': '9876543210',
                    'address': '15 Main St, Chennai',
                }),
                content_type='application/json',
                HTTP_AUTHORIZATION=f'Bearer {token}',
            )
        self.assertEqual(create_res.status_code, 200)
        self.assertEqual(create_res.json()['razorpay_order_id'], 'order_api_rzp_1')

        sig = hmac.new(
            b'rzp_secret_api',
            b'order_api_rzp_1|pay_api_rzp_1',
            hashlib.sha256,
        ).hexdigest()
        verify_res = self.client.post(
            reverse('api:checkout_razorpay_verify'),
            data=json.dumps({
                'razorpay_order_id': 'order_api_rzp_1',
                'razorpay_payment_id': 'pay_api_rzp_1',
                'razorpay_signature': sig,
            }),
            content_type='application/json',
            HTTP_AUTHORIZATION=f'Bearer {token}',
        )
        self.assertEqual(verify_res.status_code, 200)
        order = Order.objects.get(id=verify_res.json()['order']['id'])
        self.assertEqual(order.payment_method, 'Razorpay')
        self.assertEqual(order.payment_status, 'Completed')

    def test_manager_token_apis_and_items_subproducts_separation(self):
        unauth = self.client.get(reverse('api:manager_dashboard'))
        self.assertEqual(unauth.status_code, 401)

        login_res = self.client.post(
            reverse('api:manager_login'),
            data=json.dumps({'username': 'api_mgr', 'password': 'secret'}),
            content_type='application/json',
        )
        self.assertEqual(login_res.status_code, 200)
        mgr_token = login_res.json()['token']
        self.client.logout()

        # Manager Items API returns BOTH Item and SubProduct
        items_res = self.client.get(
            reverse('api:manager_items'),
            HTTP_AUTHORIZATION=f'Bearer {mgr_token}',
        )
        self.assertEqual(items_res.status_code, 200)
        item_names = {row['name'] for row in items_res.json()['items']}
        self.assertEqual(item_names, {'Bloom pen', 'Silk Ribbon'})

        # Manager SubProducts API returns SubProduct ONLY
        sp_res = self.client.get(
            reverse('api:manager_sub_products'),
            HTTP_AUTHORIZATION=f'Bearer {mgr_token}',
        )
        self.assertEqual(sp_res.status_code, 200)
        sp_names = {row['name'] for row in sp_res.json()['sub_products']}
        self.assertEqual(sp_names, {'Bloom pen'})

        # Footer API updates storefront footer
        footer_save = self.client.post(
            reverse('api:manager_footer'),
            data=json.dumps({'brand_name': 'KAVS DECOUPLED'}),
            content_type='application/json',
            HTTP_AUTHORIZATION=f'Bearer {mgr_token}',
        )
        self.assertEqual(footer_save.status_code, 200)
        boot = self.client.get(reverse('api:bootstrap'))
        self.assertEqual(boot.json()['footer']['brand_name'], 'KAVS DECOUPLED')

    def test_backend_only_mode_disables_ssr_and_returns_health_json(self):
        import importlib
        from django.urls import clear_url_caches
        import gf.urls as gf_urls

        try:
            with override_settings(SERVE_LEGACY_FRONTEND=False):
                importlib.reload(gf_urls)
                clear_url_caches()

                root_resp = self.client.get('/')
                self.assertEqual(root_resp.status_code, 200)
                self.assertEqual(root_resp.json()['ok'], True)
                self.assertEqual(root_resp.json()['backend_only'], True)

                ssr_mgr = self.client.get('/manager/orders/')
                self.assertEqual(ssr_mgr.status_code, 404)

                api_health = self.client.get('/api/health/')
                self.assertEqual(api_health.status_code, 200)
        finally:
            importlib.reload(gf_urls)
            clear_url_caches()

    def test_imagekit_upload_and_storage_url_persistence(self):
        import io
        from PIL import Image
        from django.core.files.uploadedfile import SimpleUploadedFile
        from customer.imagekit_service import ImageKitMediaStorage, upload_product_image
        from api.models import ApiAuthToken

        # Create valid 1x1 PNG in memory so Pillow ImageField validation passes
        buf = io.BytesIO()
        Image.new('RGB', (1, 1), color=(255, 0, 0)).save(buf, format='PNG')
        png_bytes = buf.getvalue()

        fake_client = MagicMock()
        fake_client.files.upload.return_value = MagicMock(
            url='https://ik.imagekit.io/demo_store/gift-shop/products/teddy_bear_test_long_filename_12345.png'
        )

        with patch.dict('os.environ', {'IMAGEKIT_PRIVATE_KEY': 'private_test_key'}), patch(
            'customer.imagekit_service.ImageKit', return_value=fake_client
        ):
            # Direct helper test matching user snippet interface
            hosted = upload_product_image(png_bytes, 'teddy.png')
            self.assertEqual(
                hosted,
                'https://ik.imagekit.io/demo_store/gift-shop/products/teddy_bear_test_long_filename_12345.png',
            )
            fake_client.files.upload.assert_called_once()
            call_kwargs = fake_client.files.upload.call_args.kwargs
            self.assertEqual(call_kwargs['file_name'], 'teddy.png')
            self.assertEqual(call_kwargs['folder'], '/gift-shop/products')

            # Storage integration through Product ImageField + Manager API upload
            login_res = self.client.post(
                reverse('api:manager_login'),
                data=json.dumps({'username': 'api_mgr', 'password': 'secret'}),
                content_type='application/json',
            )
            self.assertEqual(login_res.status_code, 200)
            mgr_token = login_res.json()['token']
            self.client.logout()

            img_upload = SimpleUploadedFile('teddy.png', png_bytes, content_type='image/png')
            ik_storage = ImageKitMediaStorage()
            with patch.object(self.prod.image_1.field, 'storage', ik_storage):
                res = self.client.post(
                    reverse('api:manager_product_add'),
                    data={
                        'category': self.cat.id,
                        'name': 'ImageKit Plush Bear',
                        'price': '599.00',
                        'stock': '12',
                        'image_1': img_upload,
                    },
                    HTTP_AUTHORIZATION=f'Bearer {mgr_token}',
                )
            self.assertEqual(res.status_code, 201)
            body = res.json()['product']
            self.assertEqual(
                body['image_url'],
                'https://ik.imagekit.io/demo_store/gift-shop/products/teddy_bear_test_long_filename_12345.png',
            )
            self.assertEqual(body['image_1'], body['image_url'])
            created = Product.objects.get(pk=body['id'])
            self.assertEqual(
                created.image_1.name,
                'https://ik.imagekit.io/demo_store/gift-shop/products/teddy_bear_test_long_filename_12345.png',
            )

        # Public key guard returns clean error instead of silent failure
        with patch.dict('os.environ', {'IMAGEKIT_PRIVATE_KEY': 'public_wrong_key'}):
            with self.assertRaises(RuntimeError) as ctx:
                upload_product_image(png_bytes, 'teddy.png')
            self.assertIn('Public Key', str(ctx.exception))

        # Unhandled /api/ exceptions return JSON + CORS headers rather than HTML 500
        with patch(
            'api.views_manager.Category.objects.create',
            side_effect=RuntimeError('Simulated DB sequence or storage failure'),
        ):
            err_res = self.client.post(
                reverse('api:manager_category_add'),
                data=json.dumps({'name': 'Exploding Cat'}),
                content_type='application/json',
                HTTP_AUTHORIZATION=f'Bearer {mgr_token}',
                HTTP_ORIGIN='https://kavs-gift-studio.vercel.app',
            )
        self.assertEqual(err_res.status_code, 500)
        self.assertEqual(err_res['Access-Control-Allow-Origin'], 'https://kavs-gift-studio.vercel.app')
        self.assertFalse(err_res.json()['success'])
        self.assertIn('Simulated DB sequence or storage failure', err_res.json()['message'])
