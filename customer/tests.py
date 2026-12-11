from decimal import Decimal
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from customer.models import Cart, CartItem, Category, Item, Product, SubProduct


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
