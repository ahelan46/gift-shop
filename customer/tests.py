from decimal import Decimal
import hashlib
import hmac
import json
from datetime import date, timedelta
from unittest.mock import MagicMock, patch
from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from customer.models import (
    Cart, CartBoxItem, CartItem, Category, Coupon, FooterSettings, Item,
    Order, OrderBoxItem, OrderItem, Product, SubProduct
)


class BuyNowTests(TestCase):
    """Tests for product detail Buy Now flow."""

    def setUp(self):
        self.user = User.objects.create_user(username='buyer', password='secret')
        self.cat = Category.objects.create(name='Hampers', slug='hampers')
        self.product = Product.objects.create(
            category=self.cat,
            name='Box Hampers',
            slug='box-hampers',
            description='Curated hamper',
            price=Decimal('719.00'),
            discount_price=Decimal('707.83'),
            stock=10,
            image_1='products/box.jpg',
        )

    def test_product_detail_renders_buy_now_submit_button(self):
        resp = self.client.get(reverse('customer:product_details', args=[self.product.slug]))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'name="buy_now"')
        self.assertContains(resp, 'value="1"')
        self.assertContains(resp, 'type="submit" name="buy_now"')

    def test_buy_now_adds_item_and_redirects_to_checkout(self):
        self.client.force_login(self.user)
        resp = self.client.post(
            reverse('customer:add_to_cart', args=[self.product.id]),
            {'quantity': 2, 'buy_now': '1'},
        )
        self.assertRedirects(resp, reverse('customer:checkout'))
        cart = Cart.objects.get(user=self.user)
        item = CartItem.objects.get(cart=cart, product=self.product)
        self.assertEqual(item.quantity, 2)

    def test_add_to_cart_still_redirects_to_cart_without_buy_now(self):
        self.client.force_login(self.user)
        resp = self.client.post(
            reverse('customer:add_to_cart', args=[self.product.id]),
            {'quantity': 1},
        )
        self.assertRedirects(resp, reverse('customer:cart'))

    def test_available_options_render_in_box_grid_and_add_subproduct(self):
        sp = SubProduct.objects.create(
            product=self.product,
            name='Munch',
            price=Decimal('10.00'),
            stock=5,
        )
        resp = self.client.get(reverse('customer:product_details', args=[self.product.slug]))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'class="options-section-box"')
        self.assertContains(resp, 'class="options-grid"')
        self.assertContains(resp, 'class="option-box-card"')
        self.assertContains(resp, f'name="subproduct_id" value="{sp.id}"')

        html = resp.content.decode('utf-8')
        self.assertGreater(html.find('class="options-section-box"'), html.find('id="purchaseForm"'))
        self.assertLess(html.find('class="options-section-box"'), html.find('id="reviewsSection"'))

        self.client.force_login(self.user)
        add_resp = self.client.post(
            reverse('customer:add_to_cart', args=[self.product.id]),
            {'subproduct_id': sp.id, 'quantity': 1},
        )
        self.assertRedirects(add_resp, reverse('customer:cart'))
        self.assertTrue(CartItem.objects.filter(product=self.product, subproduct=sp).exists())

    def test_remove_included_subproduct_and_add_replacement_item(self):
        munch = SubProduct.objects.create(
            product=self.product,
            name='Munch',
            price=Decimal('10.00'),
            stock=10,
        )
        bloom_pen = SubProduct.objects.create(
            product=self.product,
            name='Bloom pen',
            price=Decimal('50.00'),
            stock=10,
        )
        kitkat = Item.objects.create(
            category=self.cat,
            name='KitKat',
            slug='kitkat',
            cost_price=Decimal('20.00'),
            stock=15,
        )
        self.product.refresh_from_db()
        # Product final_price is now 10 + 50 = 60.00 via SubProduct post_save signal

        detail_resp = self.client.get(reverse('customer:product_details', args=[self.product.slug]))
        self.assertEqual(detail_resp.status_code, 200)
        self.assertContains(detail_resp, 'id="includedBoxGrid"')
        self.assertContains(detail_resp, 'js-toggle-subproduct')
        self.assertContains(detail_resp, 'js-toggle-addon')
        self.assertContains(detail_resp, 'js-remove-added-item')
        self.assertContains(detail_resp, 'KitKat')

        self.client.force_login(self.user)
        resp = self.client.post(
            reverse('customer:add_to_cart', args=[self.product.id]),
            {
                'quantity': 1,
                f'subproduct_qty_{munch.id}': '0',
                'addons': [str(kitkat.id)],
                'box_note': 'Removed: Munch | Added: KitKat',
                'buy_now': '1',
            },
        )
        self.assertRedirects(resp, reverse('customer:checkout'))

        cart = Cart.objects.get(user=self.user)
        main_item = CartItem.objects.get(cart=cart, product=self.product, subproduct__isnull=True)
        removed_item = CartItem.objects.get(cart=cart, product=self.product, subproduct=munch)
        self.assertEqual(removed_item.quantity, 0)
        self.assertEqual(removed_item.total_item_price, Decimal('-10.00'))
        self.assertIn(kitkat, main_item.addons.all())
        self.assertEqual(main_item.custom_message, 'Removed: Munch | Added: KitKat')
        self.assertEqual(main_item.total_item_price, Decimal('80.00'))

        # Cart view shows net subtotal = 60 - 10 + 20 = 70.00
        cart_resp = self.client.get(reverse('customer:cart'))
        self.assertEqual(cart_resp.status_code, 200)
        self.assertEqual(cart_resp.context['subtotal'], Decimal('70.00'))
        self.assertContains(cart_resp, 'Removed: Munch | Added: KitKat')
        self.assertContains(cart_resp, 'KitKat')
        self.assertContains(cart_resp, '(Removed)')

    def test_product_buy_page_displays_all_manager_items_including_subproducts_and_adds_glassmorphic_addons(self):
        other_prod = Product.objects.create(
            category=self.cat,
            name='Other Gift Box',
            slug='other-gift-box',
            description='Another hamper',
            price=Decimal('200.00'),
            stock=5,
            image_1='products/other.jpg',
        )
        other_sp = SubProduct.objects.create(
            product=other_prod,
            name='Bloom pen',
            price=Decimal('50.00'),
            stock=6,
        )
        standalone_item = Item.objects.create(
            category=self.cat,
            name='Satin Bow',
            slug='satin-bow',
            cost_price=Decimal('30.00'),
            stock=8,
        )

        detail_resp = self.client.get(reverse('customer:product_details', args=[self.product.slug]))
        self.assertEqual(detail_resp.status_code, 200)
        self.assertContains(detail_resp, 'Bloom pen')
        self.assertContains(detail_resp, 'Satin Bow')
        self.assertContains(detail_resp, f'data-addon-id="sp-{other_sp.id}"')
        self.assertContains(detail_resp, f'data-addon-id="item-{standalone_item.id}"')
        self.assertContains(detail_resp, 'option-glass-card')
        self.assertContains(detail_resp, 'backdrop-filter: blur(14px)')

        self.client.force_login(self.user)
        add_resp = self.client.post(
            reverse('customer:add_to_cart', args=[self.product.id]),
            {
                'quantity': 1,
                'addons': [f'item-{standalone_item.id}', f'sp-{other_sp.id}'],
                'box_note': 'Added: Satin Bow, Bloom pen',
            },
        )
        self.assertRedirects(add_resp, reverse('customer:cart'))

        cart = Cart.objects.get(user=self.user)
        ci = CartItem.objects.get(cart=cart, product=self.product, subproduct__isnull=True)
        self.assertIn(standalone_item, ci.addons.all())
        self.assertIn(other_sp, ci.addon_subproducts.all())
        # Product discount_price 707.83 + 30.00 + 50.00 = 787.83
        self.assertEqual(ci.total_item_price, Decimal('787.83'))

        cart_resp = self.client.get(reverse('customer:cart'))
        self.assertEqual(cart_resp.status_code, 200)
        self.assertContains(cart_resp, 'Bloom pen')
        self.assertContains(cart_resp, 'Satin Bow')


class HomeScrollArrowsAndFooterTests(TestCase):
    """Tests for category heading, (< >) scroller arrows, and dynamic storefront footer."""

    def setUp(self):
        self.cat = Category.objects.create(name='Hampers', slug='hampers')
        self.prod = Product.objects.create(
            category=self.cat,
            name='Deluxe Gift Box',
            slug='deluxe-gift-box',
            description='Curated luxury box',
            price=Decimal('500.00'),
            stock=10,
            image_1='products/deluxe.jpg',
            is_new_arrival=True,
            is_trending=True,
        )
        self.prod_2 = Product.objects.create(
            category=self.cat,
            name='Classic Gift Box',
            slug='classic-gift-box',
            description='Classic box',
            price=Decimal('350.00'),
            stock=8,
            image_1='products/classic.jpg',
            is_new_arrival=True,
        )
        self.sub = SubProduct.objects.create(
            product=self.prod,
            name='Silk Ribbon',
            price=Decimal('40.00'),
            stock=5,
        )
        self.item = Item.objects.create(
            category=self.cat,
            name='Ferrero Pack',
            slug='ferrero-pack',
            cost_price=Decimal('90.00'),
            stock=12,
        )

    def test_home_renders_category_heading_and_scroll_arrows(self):
        resp = self.client.get(reverse('customer:home'))
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode('utf-8')
        self.assertIn('Shop by Category', html)
        self.assertLess(html.find('Shop by Category'), html.find('category-circle-container'))
        # 1 category scroller + 3 product scrollers = 4 kavs-scroll-wrap blocks
        self.assertEqual(html.count('class="kavs-scroll-wrap"'), 4)
        self.assertEqual(html.count('kavs-scroll-btn prev'), 4)
        self.assertEqual(html.count('kavs-scroll-btn next'), 4)

    def test_product_details_and_shop_render_scroll_arrows_for_subproducts_items_and_products(self):
        detail_resp = self.client.get(reverse('customer:product_details', args=[self.prod.slug]))
        self.assertEqual(detail_resp.status_code, 200)
        detail_html = detail_resp.content.decode('utf-8')
        # includedBoxGrid (subproducts) + addonItemsGrid (items) + similar_products (products)
        self.assertEqual(detail_html.count('class="kavs-scroll-wrap"'), 3)

        shop_resp = self.client.get(reverse('customer:shop'))
        self.assertEqual(shop_resp.status_code, 200)
        shop_html = shop_resp.content.decode('utf-8')
        self.assertIn('Sub Products', shop_html)
        self.assertIn('Additional Items', shop_html)
        self.assertEqual(shop_html.count('class="kavs-scroll-wrap"'), 2)

    def test_footer_renders_social_channels_and_contact_details(self):
        FooterSettings.get_solo()
        resp = self.client.get(reverse('customer:home'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'class="kavs-footer"')
        self.assertContains(resp, 'fa-instagram')
        self.assertContains(resp, 'fa-whatsapp')
        self.assertContains(resp, 'fa-envelope')
        self.assertContains(resp, 'fa-facebook-f')
        self.assertContains(resp, 'fa-threads')
        self.assertContains(resp, 'KAVS GIFT STUDIO')
        self.assertContains(resp, 'contact@kavsgifts.com')


class BuildYourOwnBoxTests(TestCase):
    """End-to-end tests for Build Your Own Box customer workflow, cart, checkout, and stock."""

    def setUp(self):
        self.user = User.objects.create_user(username='box_buyer', password='secret')
        self.staff = User.objects.create_user(username='box_staff', password='secret', is_staff=True)
        self.hampers = Category.objects.create(name='Hampers', slug='hampers')
        self.bouquets = Category.objects.create(name='Bouquets', slug='bouquets')

        self.hair_bow = Product.objects.create(
            category=self.hampers,
            name='Silk Hair Bow',
            slug='silk-hair-bow',
            description='Soft satin hair bow',
            price=Decimal('150.00'),
            discount_price=Decimal('120.00'),
            stock=5,
            is_available=True,
        )
        self.chocolates = Product.objects.create(
            category=self.hampers,
            name='Artisan Chocolates',
            slug='artisan-chocolates',
            description='Rich dark chocolates',
            price=Decimal('80.00'),
            stock=10,
            is_available=True,
        )
        self.hidden_clip = Product.objects.create(
            category=self.hampers,
            name='Hidden Hair Clip',
            slug='hidden-hair-clip',
            description='Unavailable item',
            price=Decimal('60.00'),
            stock=10,
            is_available=False,
        )
        self.roses = Product.objects.create(
            category=self.bouquets,
            name='Red Roses',
            slug='red-roses',
            description='Fresh red roses',
            price=Decimal('200.00'),
            stock=6,
            is_available=True,
        )
        self.coupon = Coupon.objects.create(
            code='BOX10',
            discount_percent=10,
            max_uses=50,
            valid_from=date.today() - timedelta(days=1),
            valid_until=date.today() + timedelta(days=7),
            is_active=True,
        )

    def test_nav_links_and_dynamic_category_products_on_build_page(self):
        home_resp = self.client.get(reverse('customer:home'))
        self.assertEqual(home_resp.status_code, 200)
        self.assertContains(home_resp, reverse('customer:build_your_own_box'))

        resp = self.client.get(reverse('customer:build_your_own_box'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Hampers')
        self.assertContains(resp, 'Bouquets')
        self.assertContains(resp, 'Silk Hair Bow')
        self.assertContains(resp, 'Artisan Chocolates')
        self.assertContains(resp, 'Red Roses')
        self.assertNotContains(resp, 'Hidden Hair Clip')

        api_bouquets = self.client.get(
            reverse('customer:api_box_category_products'), {'category': 'bouquets'}
        )
        self.assertEqual(api_bouquets.status_code, 200)
        names = [p['name'] for p in api_bouquets.json()['products']]
        self.assertEqual(names, ['Red Roses'])

    def test_add_custom_box_validates_stock_and_calculates_price_on_backend(self):
        self.client.force_login(self.user)

        # Reject empty box
        empty_resp = self.client.post(
            reverse('customer:add_custom_box_to_cart'),
            {'items_json': '[]', 'category_slug': 'hampers'},
        )
        self.assertRedirects(empty_resp, reverse('customer:build_your_own_box'))
        self.assertFalse(CartItem.objects.exists())

        # Reject unavailable product
        unavail_resp = self.client.post(
            reverse('customer:add_custom_box_to_cart'),
            {
                'items_json': json.dumps([{'product_id': self.hidden_clip.id, 'quantity': 1}]),
                'category_slug': 'hampers',
            },
        )
        self.assertRedirects(unavail_resp, reverse('customer:build_your_own_box'))
        self.assertFalse(CartItem.objects.exists())

        # Reject quantity exceeding stock (hair_bow stock=5)
        over_resp = self.client.post(
            reverse('customer:add_custom_box_to_cart'),
            {
                'items_json': json.dumps([{'product_id': self.hair_bow.id, 'quantity': 6}]),
                'category_slug': 'hampers',
            },
        )
        self.assertRedirects(over_resp, reverse('customer:build_your_own_box'))
        self.assertFalse(CartItem.objects.exists())

        # Valid multi-product selection: 2 * 120 + 3 * 80 = 480.00
        ok_resp = self.client.post(
            reverse('customer:add_custom_box_to_cart'),
            {
                'items_json': json.dumps([
                    {'product_id': self.hair_bow.id, 'quantity': 2},
                    {'product_id': self.chocolates.id, 'quantity': 3},
                ]),
                'category_slug': 'hampers',
                'box_title': 'Birthday Hamper Box',
                'gift_message': 'Happy Birthday!',
            },
        )
        self.assertRedirects(ok_resp, reverse('customer:cart'))

        cart = Cart.objects.get(user=self.user)
        ci = CartItem.objects.get(cart=cart, is_custom_box=True)
        self.assertIsNone(ci.product)
        self.assertEqual(ci.category, self.hampers)
        self.assertEqual(ci.custom_name, 'Birthday Hamper Box')
        self.assertEqual(ci.total_item_price, Decimal('480.00'))
        self.assertEqual(ci.box_items.count(), 2)

        cart_resp = self.client.get(reverse('customer:cart'))
        self.assertEqual(cart_resp.status_code, 200)
        self.assertContains(cart_resp, 'Birthday Hamper Box')
        self.assertContains(cart_resp, 'Silk Hair Bow')
        self.assertContains(cart_resp, 'Artisan Chocolates')
        self.assertContains(cart_resp, '480.00')

    def test_custom_box_cart_quantity_update_checkout_coupon_and_stock_deduction(self):
        self.client.force_login(self.user)
        self.client.post(
            reverse('customer:add_custom_box_to_cart'),
            {
                'items_json': json.dumps([
                    {'product_id': self.hair_bow.id, 'quantity': 2},
                    {'product_id': self.chocolates.id, 'quantity': 2},
                ]),
                'category_slug': 'hampers',
                'box_title': 'My Custom Hamper',
            },
        )
        cart = Cart.objects.get(user=self.user)
        ci = CartItem.objects.get(cart=cart, is_custom_box=True)

        # Updating box quantity to 3 requires 6 hair_bows (> stock 5) -> rejected
        bad_upd = self.client.post(
            reverse('customer:update_cart_quantity', args=[ci.id]),
            {'quantity': 3},
        )
        self.assertRedirects(bad_upd, reverse('customer:cart'))
        ci.refresh_from_db()
        self.assertEqual(ci.quantity, 1)

        # Updating box quantity to 2 requires 4 hair_bows & 4 chocolates -> allowed (total = 800.00)
        good_upd = self.client.post(
            reverse('customer:update_cart_quantity', args=[ci.id]),
            {'quantity': 2},
        )
        self.assertRedirects(good_upd, reverse('customer:cart'))
        ci.refresh_from_db()
        self.assertEqual(ci.quantity, 2)
        self.assertEqual(ci.total_item_price, Decimal('800.00'))

        # Checkout with coupon BOX10 (10% off 800 = 80 -> 720.00, shipping free > 500)
        checkout_get = self.client.get(reverse('customer:checkout'))
        self.assertEqual(checkout_get.status_code, 200)
        self.assertContains(checkout_get, 'My Custom Hamper')

        checkout_post = self.client.post(
            reverse('customer:checkout'),
            {
                'full_name': 'Sneha',
                'phone': '9876543210',
                'address': '12 MG Road',
                'payment_method': 'UPI',
                'applied_coupon': 'BOX10',
                'redeem_points': '0',
            },
        )
        order = Order.objects.get(user=self.user)
        self.assertRedirects(checkout_post, reverse('customer:order_tracking', args=[order.id]))
        self.assertEqual(order.total_price, Decimal('720.00'))
        self.assertFalse(CartItem.objects.filter(cart=cart).exists())

        oitem = OrderItem.objects.get(order=order, is_custom_box=True)
        self.assertEqual(oitem.quantity, 2)
        self.assertEqual(oitem.price, Decimal('400.00'))
        self.assertEqual(oitem.box_items.count(), 2)

        # Stock deducted properly: 5 - 4 = 1, 10 - 4 = 6
        self.hair_bow.refresh_from_db()
        self.chocolates.refresh_from_db()
        self.assertEqual(self.hair_bow.stock, 1)
        self.assertEqual(self.chocolates.stock, 6)

        # Customer tracking & manager order/dashboard views render cleanly with custom box
        track_resp = self.client.get(reverse('customer:order_tracking', args=[order.id]))
        self.assertEqual(track_resp.status_code, 200)
        self.assertContains(track_resp, 'My Custom Hamper')
        self.assertContains(track_resp, 'Silk Hair Bow')

        self.client.force_login(self.staff)
        for view_name in ['manager:dashboard', 'manager:orders', 'manager:custom_orders']:
            mgr_resp = self.client.get(reverse(view_name))
            self.assertEqual(mgr_resp.status_code, 200)
            self.assertContains(mgr_resp, 'My Custom Hamper')

    def test_design_product_shows_only_its_own_items_and_checks_subproduct_stock(self):
        box_hamper = Product.objects.create(
            category=self.hampers,
            name='Box Hampers',
            slug='box-hampers-custom',
            description='Hamper with selectable items',
            price=Decimal('0.00'),
            stock=0,
            is_available=True,
        )
        munch = SubProduct.objects.create(
            product=box_hamper, name='Munch', price=Decimal('10.00'), stock=5
        )
        earings = SubProduct.objects.create(
            product=box_hamper, name='Earings', price=Decimal('100.00'), stock=3
        )
        rose_bouquet = Product.objects.create(
            category=self.bouquets,
            name='Rose Bouquet',
            slug='rose-bouquet-custom',
            description='Bouquet with flowers',
            price=Decimal('0.00'),
            stock=0,
            is_available=True,
        )
        red_rose = SubProduct.objects.create(
            product=rose_bouquet, name='Red Rose', price=Decimal('50.00'), stock=4
        )

        # API returns sub_product_count and ONLY items inside Box Hampers for hampers
        api_resp = self.client.get(
            reverse('customer:api_box_category_products'), {'category': 'hampers'}
        )
        self.assertEqual(api_resp.status_code, 200)
        prod_data = next(p for p in api_resp.json()['products'] if p['id'] == box_hamper.id)
        self.assertEqual(prod_data['sub_product_count'], 2)
        sub_names = {sp['name'] for sp in prod_data['sub_products']}
        self.assertEqual(sub_names, {'Munch', 'Earings'})

        self.client.force_login(self.user)

        # Reject subproduct that does not belong to the chosen parent product
        mismatch_resp = self.client.post(
            reverse('customer:add_custom_box_to_cart'),
            {
                'items_json': json.dumps([{'subproduct_id': red_rose.id, 'quantity': 1}]),
                'category_slug': 'hampers',
                'parent_product_id': str(box_hamper.id),
            },
        )
        self.assertRedirects(mismatch_resp, reverse('customer:build_your_own_box'))
        self.assertFalse(CartItem.objects.filter(cart__user=self.user).exists())

        # Valid selection of items inside Box Hampers: 2 * 10 + 1 * 100 = 120.00
        ok_resp = self.client.post(
            reverse('customer:add_custom_box_to_cart'),
            {
                'items_json': json.dumps([
                    {'subproduct_id': munch.id, 'quantity': 2},
                    {'subproduct_id': earings.id, 'quantity': 1},
                ]),
                'category_slug': 'hampers',
                'parent_product_id': str(box_hamper.id),
                'box_title': 'My Designed Box Hamper',
            },
        )
        self.assertRedirects(ok_resp, reverse('customer:cart'))

        cart = Cart.objects.get(user=self.user)
        ci = CartItem.objects.get(cart=cart, is_custom_box=True)
        self.assertEqual(ci.product, box_hamper)
        self.assertEqual(ci.total_item_price, Decimal('120.00'))

        # Checkout deducts SubProduct stock and updates parent stock cleanly
        checkout_resp = self.client.post(
            reverse('customer:checkout'),
            {
                'full_name': 'Priya',
                'phone': '9876543210',
                'address': '10 Park St',
                'payment_method': 'UPI',
                'redeem_points': '0',
            },
        )
        order = Order.objects.get(user=self.user)
        self.assertRedirects(checkout_resp, reverse('customer:order_tracking', args=[order.id]))
        # 120.00 + 80.00 shipping = 200.00
        self.assertEqual(order.total_price, Decimal('200.00'))

        munch.refresh_from_db()
        earings.refresh_from_db()
        box_hamper.refresh_from_db()
        self.assertEqual(munch.stock, 3)
        self.assertEqual(earings.stock, 2)
        self.assertEqual(box_hamper.stock, 5)
        self.assertEqual(
            set(OrderBoxItem.objects.filter(order_item__order=order).values_list('product_name', flat=True)),
            {'Munch', 'Earings'},
        )

    def test_build_box_displays_all_items_and_enforces_product_item_limit_and_allowed_items(self):
        item1 = Item.objects.create(name='Rose Stem', slug='rose-stem', cost_price=Decimal('45.00'), stock=6)
        item2 = Item.objects.create(name='Ferrero Trio', slug='ferrero-trio', cost_price=Decimal('120.00'), stock=3)
        item3 = Item.objects.create(name='Silk Ribbon', slug='silk-ribbon', cost_price=Decimal('30.00'), stock=10)

        custom_prod = Product.objects.create(
            category=self.bouquets,
            name='Custom Gift Pack',
            slug='custom-gift-pack',
            description='Pick items up to manager limit',
            price=Decimal('100.00'),
            stock=10,
            image_1='products/custom-pack.jpg',
            item_limit=3,
        )
        custom_prod.allowed_items.add(item1, item2)

        page_resp = self.client.get(reverse('customer:build_your_own_box'))
        self.assertEqual(page_resp.status_code, 200)
        self.assertContains(page_resp, 'Rose Stem')
        self.assertContains(page_resp, 'Ferrero Trio')
        self.assertContains(page_resp, 'Silk Ribbon')

        api_resp = self.client.get(
            reverse('customer:api_box_category_products'),
            {'category': self.bouquets.slug},
        )
        self.assertEqual(api_resp.status_code, 200)
        api_data = api_resp.json()
        self.assertEqual({i['name'] for i in api_data['all_items']}, {'Rose Stem', 'Ferrero Trio', 'Silk Ribbon'})
        pack_entry = next(p for p in api_data['products'] if p['id'] == custom_prod.id)
        self.assertEqual(pack_entry['item_limit'], 3)
        self.assertEqual(set(pack_entry['allowed_item_ids']), {item1.id, item2.id})

        self.client.force_login(self.user)

        # Reject exceeding item_limit (2 + 2 = 4 > 3)
        over_limit = self.client.post(
            reverse('customer:add_custom_box_to_cart'),
            {
                'category_slug': self.bouquets.slug,
                'parent_product_id': str(custom_prod.id),
                'items_json': json.dumps([
                    {'item_id': item1.id, 'quantity': 2},
                    {'item_id': item2.id, 'quantity': 2},
                ]),
            },
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(over_limit.status_code, 400)
        self.assertIn('allows at most 3', over_limit.json()['message'].lower())

        # Reject disallowed item when product restricts allowed_items
        disallowed = self.client.post(
            reverse('customer:add_custom_box_to_cart'),
            {
                'category_slug': self.bouquets.slug,
                'parent_product_id': str(custom_prod.id),
                'items_json': json.dumps([{'item_id': item3.id, 'quantity': 1}]),
            },
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(disallowed.status_code, 400)

        # Valid custom selection within limit (2 * 45 + 1 * 120 = 210)
        ok_resp = self.client.post(
            reverse('customer:add_custom_box_to_cart'),
            {
                'category_slug': self.bouquets.slug,
                'parent_product_id': str(custom_prod.id),
                'items_json': json.dumps([
                    {'item_id': item1.id, 'quantity': 2},
                    {'item_id': item2.id, 'quantity': 1},
                ]),
            },
        )
        self.assertRedirects(ok_resp, reverse('customer:cart'))
        cart_item = CartItem.objects.filter(cart__user=self.user, is_custom_box=True).latest('id')
        self.assertEqual(cart_item.box_unit_price, Decimal('210.00'))

        # Checkout deducts Item stock and creates OrderBoxItem linked to Item
        checkout_resp = self.client.post(
            reverse('customer:checkout'),
            {
                'full_name': 'Alice Customer',
                'phone': '9876543210',
                'address': '10 Rose Lane, Chennai, TN - 600001',
                'payment_method': 'UPI',
                'redeem_points': '0',
            },
        )
        order = Order.objects.filter(user=self.user).latest('id')
        self.assertRedirects(checkout_resp, reverse('customer:order_tracking', args=[order.id]))
        item1.refresh_from_db()
        item2.refresh_from_db()
        self.assertEqual(item1.stock, 4)
        self.assertEqual(item2.stock, 2)
        order_box_items = OrderBoxItem.objects.filter(order_item__order=order)
        self.assertEqual(
            set(order_box_items.values_list('item_id', 'quantity')),
            {(item1.id, 2), (item2.id, 1)},
        )


class RazorpayPaymentTests(TestCase):
    """Tests for Razorpay order creation, HMAC signature verification, and checkout completion."""

    def setUp(self):
        self.user = User.objects.create_user(username='rzp_buyer', password='secret')
        self.category = Category.objects.create(name='Hampers', slug='hampers')
        self.product = Product.objects.create(
            category=self.category,
            name='Signature Hamper',
            slug='signature-hamper',
            description='Curated gift hamper',
            price=Decimal('600.00'),
            stock=5,
            is_available=True,
        )
        self.coupon = Coupon.objects.create(
            code='RZP10',
            discount_percent=10,
            max_uses=50,
            valid_from=date.today() - timedelta(days=1),
            valid_until=date.today() + timedelta(days=10),
            is_active=True,
        )
        self.client.force_login(self.user)
        cart = Cart.objects.create(user=self.user)
        CartItem.objects.create(cart=cart, product=self.product, quantity=1)

    @override_settings(RAZORPAY_KEY_ID='', RAZORPAY_KEY_SECRET='')
    def test_missing_api_keys_shows_pending_and_blocks_order_creation(self):
        page = self.client.get(reverse('customer:checkout'))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, 'API Key Pending')

        resp = self.client.post(
            reverse('customer:create_razorpay_order'),
            data=json.dumps({
                'full_name': 'Kaviya',
                'phone': '9876543210',
                'address': '12 Anna Nagar, Chennai',
            }),
            content_type='application/json',
        )
        self.assertEqual(resp.status_code, 400)
        data = resp.json()
        self.assertFalse(data['success'])
        self.assertIn('not configured', data['message'].lower())
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 5)
        self.assertEqual(Order.objects.count(), 0)

    def test_direct_checkout_post_with_razorpay_does_not_create_unverified_order(self):
        resp = self.client.post(
            reverse('customer:checkout'),
            {
                'full_name': 'Kaviya',
                'phone': '9876543210',
                'address': '12 Anna Nagar, Chennai',
                'payment_method': 'Razorpay',
                'redeem_points': '0',
            },
        )
        self.assertRedirects(resp, reverse('customer:checkout'))
        self.assertEqual(Order.objects.count(), 0)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 5)

    @override_settings(RAZORPAY_KEY_ID='rzp_test_demo123', RAZORPAY_KEY_SECRET='secret_demo456')
    def test_create_order_reject_bad_signature_and_complete_valid_payment(self):
        page = self.client.get(reverse('customer:checkout'))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, 'Ready')

        # 600 subtotal - 10% coupon (60) + 50 gift wrap + 0 shipping = 590.00 -> 59000 paise
        mock_api_resp = MagicMock()
        mock_api_resp.read.return_value = json.dumps({
            'id': 'order_rzp_test_001',
            'amount': 59000,
            'currency': 'INR',
        }).encode('utf-8')
        mock_api_resp.__enter__.return_value = mock_api_resp
        mock_api_resp.__exit__.return_value = False

        with patch('urllib.request.urlopen', return_value=mock_api_resp) as mock_urlopen:
            create_resp = self.client.post(
                reverse('customer:create_razorpay_order'),
                data=json.dumps({
                    'full_name': 'Kaviya',
                    'phone': '9876543210',
                    'address': '12 Anna Nagar, Chennai',
                    'gift_wrap': True,
                    'gift_message': 'Happy Birthday!',
                    'applied_coupon': 'RZP10',
                    'redeem_points': 0,
                }),
                content_type='application/json',
            )

        self.assertEqual(create_resp.status_code, 200)
        create_data = create_resp.json()
        self.assertTrue(create_data['success'])
        self.assertEqual(create_data['key_id'], 'rzp_test_demo123')
        self.assertEqual(create_data['razorpay_order_id'], 'order_rzp_test_001')
        self.assertEqual(create_data['amount'], 59000)

        sent_req = mock_urlopen.call_args[0][0]
        sent_body = json.loads(sent_req.data.decode('utf-8'))
        self.assertEqual(sent_body['amount'], 59000)
        self.assertEqual(sent_body['currency'], 'INR')

        # Stock and cart are untouched before verification
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 5)
        self.assertEqual(Order.objects.count(), 0)

        # Tampered signature is rejected
        bad_verify = self.client.post(
            reverse('customer:verify_razorpay_payment'),
            data=json.dumps({
                'razorpay_order_id': 'order_rzp_test_001',
                'razorpay_payment_id': 'pay_rzp_test_999',
                'razorpay_signature': 'tampered_sig',
            }),
            content_type='application/json',
        )
        self.assertEqual(bad_verify.status_code, 400)
        self.assertFalse(bad_verify.json()['success'])
        self.assertEqual(Order.objects.count(), 0)

        # Valid HMAC-SHA256 signature completes order, deducts stock, and clears cart
        rzp_order_id = 'order_rzp_test_001'
        rzp_payment_id = 'pay_rzp_test_999'
        valid_sig = hmac.new(
            b'secret_demo456',
            f'{rzp_order_id}|{rzp_payment_id}'.encode('utf-8'),
            hashlib.sha256,
        ).hexdigest()

        ok_verify = self.client.post(
            reverse('customer:verify_razorpay_payment'),
            data=json.dumps({
                'razorpay_order_id': rzp_order_id,
                'razorpay_payment_id': rzp_payment_id,
                'razorpay_signature': valid_sig,
            }),
            content_type='application/json',
        )
        self.assertEqual(ok_verify.status_code, 200)
        verify_data = ok_verify.json()
        self.assertTrue(verify_data['success'])

        order = Order.objects.get(id=verify_data['order_id'])
        self.assertEqual(order.payment_method, 'Razorpay')
        self.assertEqual(order.payment_status, 'Completed')
        self.assertEqual(order.razorpay_order_id, rzp_order_id)
        self.assertEqual(order.razorpay_payment_id, rzp_payment_id)
        self.assertEqual(order.total_price, Decimal('590.00'))

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 4)
        self.assertFalse(CartItem.objects.filter(cart__user=self.user).exists())

        tracking_resp = self.client.get(verify_data['redirect_url'])
        self.assertEqual(tracking_resp.status_code, 200)
        self.assertContains(tracking_resp, rzp_payment_id)

        # Duplicate verification callback is idempotent
        repeat_verify = self.client.post(
            reverse('customer:verify_razorpay_payment'),
            data=json.dumps({
                'razorpay_order_id': rzp_order_id,
                'razorpay_payment_id': rzp_payment_id,
                'razorpay_signature': valid_sig,
            }),
            content_type='application/json',
        )
        self.assertEqual(repeat_verify.status_code, 200)
        self.assertEqual(Order.objects.count(), 1)
