from decimal import Decimal
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from customer.models import Category, FooterSettings, Item, Order, OrderItem, Product, SubProduct


class BulkDeleteTests(TestCase):
    """Tests for manager multi-select bulk deletion views and templates."""

    def setUp(self):
        self.staff = User.objects.create_user(
            username='mgr_staff', password='secret', is_staff=True
        )
        self.customer = User.objects.create_user(
            username='cust_user', password='secret', is_staff=False
        )
        self.cat1 = Category.objects.create(name='Cat One', slug='cat-one')
        self.cat2 = Category.objects.create(name='Cat Two', slug='cat-two')
        self.cat3 = Category.objects.create(name='Cat Three', slug='cat-three')

        self.prod1 = Product.objects.create(
            category=self.cat3,
            name='Prod One',
            slug='prod-one',
            description='Desc 1',
            price=Decimal('100.00'),
            stock=5,
            image_1='products/p1.jpg',
        )
        self.prod2 = Product.objects.create(
            category=self.cat3,
            name='Prod Two',
            slug='prod-two',
            description='Desc 2',
            price=Decimal('200.00'),
            stock=5,
            image_1='products/p2.jpg',
        )
        self.prod3 = Product.objects.create(
            category=self.cat3,
            name='Prod Three',
            slug='prod-three',
            description='Desc 3',
            price=Decimal('300.00'),
            stock=5,
            image_1='products/p3.jpg',
        )

        self.sp1 = SubProduct.objects.create(
            product=self.prod3, name='Sub 1', price=Decimal('50.00'), stock=3
        )
        self.sp2 = SubProduct.objects.create(
            product=self.prod3, name='Sub 2', price=Decimal('75.00'), stock=4
        )
        self.sp3 = SubProduct.objects.create(
            product=self.prod3, name='Sub 3', price=Decimal('25.00'), stock=2
        )

        self.item1 = Item.objects.create(
            category=self.cat3, name='Item 1', slug='item-1', cost_price=Decimal('10.00'), stock=5
        )
        self.item2 = Item.objects.create(
            category=self.cat3, name='Item 2', slug='item-2', cost_price=Decimal('20.00'), stock=5
        )
        self.item3 = Item.objects.create(
            category=self.cat3, name='Item 3', slug='item-3', cost_price=Decimal('30.00'), stock=5
        )

    def test_bulk_delete_requires_staff(self):
        urls = [
            reverse('manager:categories_bulk_delete'),
            reverse('manager:products_bulk_delete'),
            reverse('manager:items_bulk_delete'),
            reverse('manager:sub_products_bulk_delete'),
        ]
        for url in urls:
            resp = self.client.post(url, {'ids': [1]})
            self.assertEqual(resp.status_code, 302)
            self.assertIn('/manager/login/', resp.url)

        self.client.force_login(self.customer)
        for url in urls:
            resp = self.client.post(url, {'ids': [1]})
            self.assertEqual(resp.status_code, 302)
            self.assertIn('/manager/login/', resp.url)

    def test_pages_render_bulk_delete_controls(self):
        self.client.force_login(self.staff)
        for view_name in [
            'manager:categories',
            'manager:products',
            'manager:items',
            'manager:sub_products',
        ]:
            resp = self.client.get(reverse(view_name))
            self.assertEqual(resp.status_code, 200)
            self.assertContains(resp, 'id="bulkDeleteForm"')
            self.assertContains(resp, 'id="bulkActionBar"')
            self.assertContains(resp, 'bulk-select-all')
            self.assertContains(resp, 'bulk-item-checkbox')

    def test_categories_bulk_delete(self):
        self.client.force_login(self.staff)
        resp = self.client.post(
            reverse('manager:categories_bulk_delete'),
            {'ids': [self.cat1.id, self.cat2.id]},
        )
        self.assertRedirects(resp, reverse('manager:categories'))
        self.assertFalse(Category.objects.filter(id__in=[self.cat1.id, self.cat2.id]).exists())
        self.assertTrue(Category.objects.filter(id=self.cat3.id).exists())

    def test_products_bulk_delete_preserves_query(self):
        self.client.force_login(self.staff)
        resp = self.client.post(
            reverse('manager:products_bulk_delete'),
            {'ids': [self.prod1.id, self.prod2.id], 'q': 'Prod'},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp.url, f"{reverse('manager:products')}?q=Prod")
        self.assertFalse(Product.objects.filter(id__in=[self.prod1.id, self.prod2.id]).exists())
        self.assertTrue(Product.objects.filter(id=self.prod3.id).exists())

    def test_items_bulk_delete(self):
        self.client.force_login(self.staff)
        resp = self.client.post(
            reverse('manager:items_bulk_delete'),
            {'ids': [self.item1.id, self.item3.id]},
        )
        self.assertRedirects(resp, reverse('manager:items'))
        self.assertFalse(Item.objects.filter(id__in=[self.item1.id, self.item3.id]).exists())
        self.assertTrue(Item.objects.filter(id=self.item2.id).exists())

    def test_sub_products_bulk_delete_updates_parent_totals(self):
        self.client.force_login(self.staff)
        resp = self.client.post(
            reverse('manager:sub_products_bulk_delete'),
            {'ids': [self.sp1.id, self.sp2.id]},
        )
        self.assertRedirects(resp, reverse('manager:sub_products'))
        self.assertFalse(SubProduct.objects.filter(id__in=[self.sp1.id, self.sp2.id]).exists())
        self.assertTrue(SubProduct.objects.filter(id=self.sp3.id).exists())
        self.prod3.refresh_from_db()
        self.assertEqual(self.prod3.stock, 2)
        self.assertEqual(self.prod3.price, Decimal('25.00'))

    def test_empty_or_invalid_selection_safe(self):
        self.client.force_login(self.staff)
        resp = self.client.post(
            reverse('manager:items_bulk_delete'),
            {'ids': ['abc', '']},
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(Item.objects.count(), 3)


class ProductSearchAutocompleteTests(TestCase):
    """Tests for manager product live search autocomplete API and page markup."""

    def setUp(self):
        self.staff = User.objects.create_user(
            username='search_staff', password='secret', is_staff=True
        )
        self.customer = User.objects.create_user(
            username='search_cust', password='secret', is_staff=False
        )
        self.cat_hampers = Category.objects.create(name='Hampers', slug='hampers')
        self.cat_mugs = Category.objects.create(name='Mugs', slug='mugs')

        self.box_product = Product.objects.create(
            category=self.cat_hampers,
            name='Box Hampers',
            slug='box-hampers',
            description='Luxury box hamper',
            price=Decimal('719.00'),
            discount_price=Decimal('707.83'),
            stock=15,
            image_1='products/box.jpg',
        )
        self.mug_product = Product.objects.create(
            category=self.cat_mugs,
            name='Photo Mug',
            slug='photo-mug',
            description='Custom mug',
            price=Decimal('250.00'),
            stock=20,
            image_1='products/mug.jpg',
        )
        self.sub_product = SubProduct.objects.create(
            product=self.box_product,
            name='Gold Ribbon Pack',
            price=Decimal('45.00'),
            stock=12,
        )
        self.item_record = Item.objects.create(
            category=self.cat_hampers,
            name='Kraft Gift Box',
            slug='kraft-gift-box',
            cost_price=Decimal('80.00'),
            stock=30,
        )

    def test_autocomplete_requires_staff(self):
        urls = [
            reverse('manager:api_products_search'),
            reverse('manager:api_sub_products_search'),
            reverse('manager:api_items_search'),
        ]
        for url in urls:
            resp = self.client.get(url, {'q': 'Box'})
            self.assertEqual(resp.status_code, 302)
            self.assertIn('/manager/login/', resp.url)

        self.client.force_login(self.customer)
        for url in urls:
            resp = self.client.get(url, {'q': 'Box'})
            self.assertEqual(resp.status_code, 302)
            self.assertIn('/manager/login/', resp.url)

    def test_autocomplete_requires_at_least_two_characters(self):
        self.client.force_login(self.staff)
        urls = [
            reverse('manager:api_products_search'),
            reverse('manager:api_sub_products_search'),
            reverse('manager:api_items_search'),
        ]
        for url in urls:
            for query in ['', 'b', ' B ']:
                resp = self.client.get(url, {'q': query})
                self.assertEqual(resp.status_code, 200)
                self.assertEqual(resp.json(), {'results': []})

    def test_autocomplete_returns_matching_products_with_edit_url(self):
        self.client.force_login(self.staff)
        self.box_product.refresh_from_db()
        url = reverse('manager:api_products_search')
        resp = self.client.get(url, {'q': 'bo'})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(len(data['results']), 1)
        item = data['results'][0]
        self.assertEqual(item['id'], self.box_product.id)
        self.assertEqual(item['name'], 'Box Hampers')
        self.assertEqual(item['category'], 'Hampers')
        self.assertEqual(item['price'], str(self.box_product.final_price))
        self.assertEqual(
            item['edit_url'],
            reverse('manager:product_edit', args=[self.box_product.id]),
        )

    def test_autocomplete_returns_matching_sub_products_and_items(self):
        self.client.force_login(self.staff)

        sp_resp = self.client.get(
            reverse('manager:api_sub_products_search'), {'q': 'Ribbon'}
        )
        self.assertEqual(sp_resp.status_code, 200)
        sp_results = sp_resp.json()['results']
        self.assertEqual(len(sp_results), 1)
        self.assertEqual(sp_results[0]['id'], self.sub_product.id)
        self.assertEqual(sp_results[0]['name'], 'Gold Ribbon Pack')
        self.assertEqual(sp_results[0]['badge'], 'Box Hampers')
        self.assertEqual(
            sp_results[0]['edit_url'],
            reverse('manager:sub_product_edit', args=[self.sub_product.id]),
        )

        item_resp = self.client.get(
            reverse('manager:api_items_search'), {'q': 'Kraft'}
        )
        self.assertEqual(item_resp.status_code, 200)
        item_results = item_resp.json()['results']
        self.assertEqual(len(item_results), 1)
        self.assertEqual(item_results[0]['id'], self.item_record.id)
        self.assertEqual(item_results[0]['name'], 'Kraft Gift Box')
        self.assertEqual(item_results[0]['badge'], 'Hampers')
        self.assertEqual(
            item_results[0]['edit_url'],
            reverse('manager:item_edit', args=[self.item_record.id]),
        )

    def test_autocomplete_no_matches_returns_empty_list(self):
        self.client.force_login(self.staff)
        for url_name in [
            'manager:api_products_search',
            'manager:api_sub_products_search',
            'manager:api_items_search',
        ]:
            resp = self.client.get(reverse(url_name), {'q': 'zzzz'})
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp.json(), {'results': []})

    def test_search_pages_keep_forms_and_render_autocomplete_elements(self):
        self.client.force_login(self.staff)

        prod_resp = self.client.get(reverse('manager:products'), {'q': 'Box'})
        self.assertEqual(prod_resp.status_code, 200)
        self.assertContains(prod_resp, 'id="productSearchInput"')
        self.assertContains(prod_resp, 'id="productSearchDropdown"')
        self.assertContains(prod_resp, 'No results found')
        self.assertContains(prod_resp, 'type="submit"')
        self.assertContains(prod_resp, 'Box Hampers')
        self.assertNotContains(prod_resp, 'Photo Mug')

        sp_resp = self.client.get(reverse('manager:sub_products'), {'q': 'Ribbon'})
        self.assertEqual(sp_resp.status_code, 200)
        self.assertContains(sp_resp, 'id="subProductSearchInput"')
        self.assertContains(sp_resp, 'id="subProductSearchDropdown"')
        self.assertContains(sp_resp, 'No results found')
        self.assertContains(sp_resp, 'type="submit"')
        self.assertContains(sp_resp, 'Gold Ribbon Pack')

        item_resp = self.client.get(reverse('manager:items'), {'q': 'Kraft'})
        self.assertEqual(item_resp.status_code, 200)
        self.assertContains(item_resp, 'id="itemSearchInput"')
        self.assertContains(item_resp, 'id="itemSearchDropdown"')
        self.assertContains(item_resp, 'No results found')
        self.assertContains(item_resp, 'type="submit"')
        self.assertContains(item_resp, 'Kraft Gift Box')


class AlphabeticalFilterTests(TestCase):
    """Tests for shared A-Z / 0-9 / All alphabetical filtering & pagination across manager views."""

    def setUp(self):
        self.staff = User.objects.create_user(
            username='alpha_staff', password='secret', is_staff=True
        )
        self.cust_alpha = User.objects.create_user(
            username='alice_buyer', password='secret', is_staff=False
        )
        self.cust_beta = User.objects.create_user(
            username='bob_buyer', password='secret', is_staff=False
        )
        self.cat_a = Category.objects.create(name='Anniversary Gifts', slug='anniversary-gifts')
        self.cat_b = Category.objects.create(name='Birthday Boxes', slug='birthday-boxes')
        self.cat_num = Category.objects.create(name='3D Lamps', slug='3d-lamps')

        self.prod_a = Product.objects.create(
            category=self.cat_a, name='Acrylic Frame', slug='acrylic-frame',
            description='Desc', price=Decimal('199.00'), stock=4, image_1='products/a.jpg',
        )
        self.prod_b = Product.objects.create(
            category=self.cat_b, name='bear Plush', slug='bear-plush',
            description='Desc', price=Decimal('299.00'), stock=2, image_1='products/b.jpg',
        )
        self.prod_num = Product.objects.create(
            category=self.cat_num, name='3D Crystal Lamp', slug='3d-crystal-lamp',
            description='Desc', price=Decimal('499.00'), stock=8, image_1='products/3d.jpg',
        )

        self.sp_a = SubProduct.objects.create(
            product=self.prod_a, name='Amber Stand', price=Decimal('50.00'), stock=3
        )
        self.sp_b = SubProduct.objects.create(
            product=self.prod_b, name='Bow Ribbon', price=Decimal('30.00'), stock=6
        )

        self.item_a = Item.objects.create(
            category=self.cat_a, name='Assorted Chocolates', slug='assorted-choc',
            cost_price=Decimal('40.00'), stock=10,
        )
        self.item_b = Item.objects.create(
            category=self.cat_b, name='Balloon Pack', slug='balloon-pack',
            cost_price=Decimal('25.00'), stock=12,
        )

    def test_alpha_bar_rendered_across_manager_listings(self):
        self.client.force_login(self.staff)
        for view_name in [
            'manager:products',
            'manager:sub_products',
            'manager:categories',
            'manager:items',
            'manager:customers',
            'manager:orders',
            'manager:inventory',
            'manager:coupons',
        ]:
            resp = self.client.get(reverse(view_name))
            self.assertEqual(resp.status_code, 200)
            self.assertContains(resp, 'id="alphaFilterBar"')
            self.assertContains(resp, 'id="alphaFilterResults"')
            self.assertContains(resp, 'data-alpha="ALL"')
            self.assertContains(resp, 'data-alpha="0-9"')
            self.assertContains(resp, 'data-alpha="A"')
            self.assertContains(resp, 'data-alpha="Z"')

    def test_alpha_filter_bar_positioned_below_pagination(self):
        self.client.force_login(self.staff)
        for view_name in [
            'manager:products',
            'manager:sub_products',
            'manager:categories',
            'manager:items',
            'manager:customers',
        ]:
            resp = self.client.get(reverse(view_name))
            self.assertEqual(resp.status_code, 200)
            html = resp.content.decode('utf-8')
            pag_pos = html.find('id="mgrPaginationBar"')
            alpha_pos = html.find('id="alphaFilterBar"')
            self.assertNotEqual(pag_pos, -1, f'Missing pagination bar on {view_name}')
            self.assertNotEqual(alpha_pos, -1, f'Missing alpha bar on {view_name}')
            self.assertLess(pag_pos, alpha_pos, f'Alpha bar must be below pagination on {view_name}')

    def test_case_insensitive_letter_and_digit_filtering(self):
        self.client.force_login(self.staff)

        # Products: lowercase 'b' matches 'bear Plush'
        resp = self.client.get(reverse('manager:products'), {'alpha': 'b'})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'bear Plush')
        self.assertNotContains(resp, 'Acrylic Frame')
        self.assertNotContains(resp, '3D Crystal Lamp')
        self.assertContains(resp, 'data-alpha="B"')

        # Products: '0-9' matches '3D Crystal Lamp'
        resp_num = self.client.get(reverse('manager:products'), {'alpha': '0-9'})
        self.assertEqual(resp_num.status_code, 200)
        self.assertContains(resp_num, '3D Crystal Lamp')
        self.assertNotContains(resp_num, 'Acrylic Frame')

        # SubProducts: 'A' matches 'Amber Stand'
        resp_sp = self.client.get(reverse('manager:sub_products'), {'alpha': 'A'})
        self.assertEqual(resp_sp.status_code, 200)
        self.assertContains(resp_sp, 'Amber Stand')
        self.assertNotContains(resp_sp, 'Bow Ribbon')

        # Categories: 'B' matches 'Birthday Boxes'
        resp_cat = self.client.get(reverse('manager:categories'), {'alpha': 'B'})
        self.assertEqual(resp_cat.status_code, 200)
        self.assertContains(resp_cat, 'Birthday Boxes')
        self.assertNotContains(resp_cat, 'Anniversary Gifts')

        # Items: 'A' matches 'Assorted Chocolates'
        resp_item = self.client.get(reverse('manager:items'), {'alpha': 'A'})
        self.assertEqual(resp_item.status_code, 200)
        self.assertContains(resp_item, 'Assorted Chocolates')
        self.assertNotContains(resp_item, 'Balloon Pack')

        # Customers: 'B' matches 'bob_buyer'
        resp_cust = self.client.get(reverse('manager:customers'), {'alpha': 'B'})
        self.assertEqual(resp_cust.status_code, 200)
        self.assertContains(resp_cust, 'bob_buyer')
        self.assertNotContains(resp_cust, 'alice_buyer')

    def test_empty_state_when_no_records_match_letter(self):
        self.client.force_login(self.staff)
        resp = self.client.get(reverse('manager:products'), {'alpha': 'Z'})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'No products found starting with "Z".')

    def test_alpha_filter_combines_with_search_and_bulk_delete(self):
        self.client.force_login(self.staff)
        Product.objects.create(
            category=self.cat_a, name='Album Book', slug='album-book',
            description='Desc', price=Decimal('150.00'), stock=5, image_1='products/al.jpg',
        )
        resp = self.client.get(reverse('manager:products'), {'q': 'Album', 'alpha': 'A'})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Album Book')
        self.assertNotContains(resp, 'Acrylic Frame')

        # Bulk delete preserves active alpha & q
        del_resp = self.client.post(
            reverse('manager:products_bulk_delete'),
            {'ids': [self.prod_a.id], 'q': 'Frame', 'alpha': 'A'},
        )
        self.assertEqual(del_resp.status_code, 302)
        self.assertIn('q=Frame', del_resp.url)
        self.assertIn('alpha=A', del_resp.url)

    def test_pagination_six_per_page_no_duplicates_and_updates_with_filters(self):
        self.client.force_login(self.staff)
        for idx in range(11):
            Product.objects.create(
                category=self.cat_a,
                name=f'Gift Item {idx:02d}',
                slug=f'gift-item-{idx}',
                description='Desc',
                price=Decimal('99.00'),
                stock=5,
                image_1='products/g.jpg',
            )
        # Total products = 14 (3 from setUp + 11 created) -> 6, 6, 2 = 3 pages
        seen_ids = []
        for page_num, expected_len in [(1, 6), (2, 6), (3, 2)]:
            resp = self.client.get(reverse('manager:products'), {'page': page_num})
            self.assertEqual(resp.status_code, 200)
            page_obj = resp.context['page_obj']
            self.assertEqual(page_obj.number, page_num)
            self.assertEqual(page_obj.paginator.per_page, 6)
            self.assertEqual(page_obj.paginator.num_pages, 3)
            self.assertEqual(page_obj.paginator.count, 14)
            self.assertEqual(len(page_obj.object_list), expected_len)
            self.assertContains(resp, f'<span class="mgr-page-link active" aria-current="page">{page_num}</span>', html=False)
            if page_num > 1:
                self.assertContains(resp, 'aria-label="Previous"')
            if page_num < 3:
                self.assertContains(resp, 'aria-label="Next"')
            seen_ids.extend([p.id for p in page_obj.object_list])

        self.assertEqual(len(seen_ids), 14)
        self.assertEqual(set(seen_ids), set(Product.objects.values_list('id', flat=True)))

        # Filtering by 'G' -> 11 products -> 2 pages (6 on page 1, 5 on page 2)
        resp_g1 = self.client.get(reverse('manager:products'), {'alpha': 'G'})
        self.assertEqual(resp_g1.status_code, 200)
        self.assertEqual(resp_g1.context['page_obj'].number, 1)
        self.assertEqual(resp_g1.context['page_obj'].paginator.num_pages, 2)
        self.assertEqual(resp_g1.context['total_count'], 11)
        self.assertEqual(len(resp_g1.context['page_obj'].object_list), 6)
        self.assertContains(resp_g1, 'data-page="2"')

        resp_g2 = self.client.get(reverse('manager:products'), {'alpha': 'G', 'page': 2})
        self.assertEqual(resp_g2.status_code, 200)
        self.assertEqual(len(resp_g2.context['page_obj'].object_list), 5)

        # Filtering by 'A' -> 1 product ('Acrylic Frame') -> 1 page
        resp_a = self.client.get(reverse('manager:products'), {'alpha': 'A'})
        self.assertEqual(resp_a.status_code, 200)
        self.assertEqual(resp_a.context['page_obj'].paginator.num_pages, 1)
        self.assertEqual(resp_a.context['total_count'], 1)
        self.assertNotContains(resp_a, 'data-page="2"')

    def test_subproducts_and_categories_pagination_six_per_page(self):
        self.client.force_login(self.staff)
        for idx in range(7):
            SubProduct.objects.create(
                product=self.prod_a,
                name=f'Charm Option {idx}',
                price=Decimal('40.00'),
                stock=4,
            )
            Category.objects.create(
                name=f'Festive Cat {idx}',
                slug=f'festive-cat-{idx}',
            )

        # SubProducts: 2 + 7 = 9 -> 2 pages (6, 3)
        sp_p1 = self.client.get(reverse('manager:sub_products'))
        self.assertEqual(sp_p1.status_code, 200)
        self.assertEqual(sp_p1.context['page_obj'].paginator.num_pages, 2)
        self.assertEqual(len(sp_p1.context['page_obj'].object_list), 6)
        sp_p2 = self.client.get(reverse('manager:sub_products'), {'page': 2})
        self.assertEqual(len(sp_p2.context['page_obj'].object_list), 3)

        # Categories: 3 + 7 = 10 -> 2 pages (6, 4)
        cat_p1 = self.client.get(reverse('manager:categories'))
        self.assertEqual(cat_p1.status_code, 200)
        self.assertEqual(cat_p1.context['page_obj'].paginator.num_pages, 2)
        self.assertEqual(len(cat_p1.context['page_obj'].object_list), 6)
        cat_p2 = self.client.get(reverse('manager:categories'), {'page': 2})
        self.assertEqual(len(cat_p2.context['page_obj'].object_list), 4)

    def test_top_right_per_page_filter_across_all_four_catalog_pages(self):
        self.client.force_login(self.staff)
        for idx in range(9):
            cat = Category.objects.create(name=f'Catalog Cat {idx}', slug=f'catalog-cat-{idx}')
            prod = Product.objects.create(
                category=cat, name=f'Catalog Prod {idx}', slug=f'catalog-prod-{idx}',
                description='Desc', price=Decimal('100.00'), stock=5, image_1='products/c.jpg',
            )
            SubProduct.objects.create(
                product=prod, name=f'Catalog Sub {idx}', price=Decimal('50.00'), stock=4
            )
            Item.objects.create(
                category=cat, name=f'Catalog Item {idx}', slug=f'catalog-item-{idx}',
                cost_price=Decimal('20.00'), stock=6,
            )

        catalog_views = [
            'manager:products',
            'manager:categories',
            'manager:sub_products',
            'manager:items',
        ]

        # Enter 2 on Products -> ONLY Products updates to 2 per page; other 3 stay at default 6
        resp_2 = self.client.get(reverse('manager:products'), {'per_page': 2})
        self.assertEqual(resp_2.status_code, 200)
        self.assertContains(resp_2, 'id="perPageInput"')
        self.assertNotContains(resp_2, 'per-page-apply-btn')
        self.assertEqual(resp_2.context['per_page'], 2)
        self.assertEqual(len(resp_2.context['page_obj'].object_list), 2)

        resp_p2 = self.client.get(reverse('manager:products'), {'page': 2})
        self.assertEqual(resp_p2.context['per_page'], 2)
        self.assertEqual(len(resp_p2.context['page_obj'].object_list), 2)

        for other_view in ['manager:categories', 'manager:sub_products', 'manager:items']:
            resp = self.client.get(reverse(other_view))
            self.assertEqual(resp.status_code, 200)
            self.assertContains(resp, 'id="perPageInput"')
            self.assertEqual(resp.context['per_page'], 6)
            self.assertEqual(len(resp.context['page_obj'].object_list), 6)

        # Each catalog page can set its own independent per_page (e.g. 5 on Categories)
        resp_5 = self.client.get(reverse('manager:categories'), {'per_page': 5})
        self.assertEqual(resp_5.status_code, 200)
        self.assertEqual(resp_5.context['per_page'], 5)
        self.assertEqual(len(resp_5.context['page_obj'].object_list), 5)

        # Products still remembers 2, while Subproducts & Items remain at 6
        self.assertEqual(self.client.get(reverse('manager:products')).context['per_page'], 2)
        self.assertEqual(self.client.get(reverse('manager:sub_products')).context['per_page'], 6)
        self.assertEqual(self.client.get(reverse('manager:items')).context['per_page'], 6)

        # Ensure pagination JS resolves relative ?page= URLs against window.location.href (not origin)
        self.assertContains(resp_5, "new URL(pageLink.getAttribute('href'), window.location.href)")
        self.assertNotContains(resp_5, "new URL(pageLink.getAttribute('href'), window.location.origin)")


class OrdersAndBusinessPaginationTests(TestCase):
    """Tests for pagination, Show per-page filter, and A-Z filter on Orders & Business pages."""

    def setUp(self):
        self.staff = User.objects.create_user(
            username='orders_staff', password='secret', is_staff=True
        )
        self.cat = Category.objects.create(name='Gifts', slug='gifts')
        self.prod = Product.objects.create(
            category=self.cat, name='Custom Mug', slug='custom-mug',
            description='Desc', price=Decimal('250.00'), stock=20, image_1='products/m.jpg',
        )
        statuses = ['Order Confirmed', 'Customization Started', 'Delivered']
        for idx in range(9):
            order = Order.objects.create(
                full_name=f'{"Alice" if idx < 5 else "Bob"} Buyer {idx}',
                phone=f'900000000{idx}',
                address='123 Main St',
                status=statuses[idx % 3],
                total_price=Decimal('250.00'),
            )
            OrderItem.objects.create(
                order=order,
                product=self.prod,
                quantity=1,
                price=Decimal('250.00'),
                custom_name=f'Name {idx}',
            )

    def test_orders_pending_processing_completed_and_custom_orders_have_pagination_and_show_filter(self):
        self.client.force_login(self.staff)
        urls = [
            reverse('manager:orders'),
            f"{reverse('manager:orders')}?status=Order+Confirmed",
            f"{reverse('manager:orders')}?status=Customization+Started",
            f"{reverse('manager:orders')}?status=Delivered",
            reverse('manager:custom_orders'),
            reverse('manager:customers'),
            reverse('manager:reviews'),
            reverse('manager:coupons'),
        ]
        for url in urls:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200)
            self.assertContains(resp, 'id="perPageInput"')
            self.assertContains(resp, 'id="alphaFilterBar"')

        # All Orders defaults to 6 per page -> 2 pages for 9 orders
        all_orders_p1 = self.client.get(reverse('manager:orders'))
        self.assertEqual(all_orders_p1.context['per_page'], 6)
        self.assertEqual(all_orders_p1.context['page_obj'].paginator.num_pages, 2)
        self.assertEqual(len(all_orders_p1.context['page_obj'].object_list), 6)

        # Changing Show to 2 on All Orders does NOT affect Pending or Custom Orders
        self.client.get(reverse('manager:orders'), {'per_page': 2})
        orders_p2 = self.client.get(reverse('manager:orders'), {'page': 2})
        self.assertEqual(orders_p2.context['per_page'], 2)
        self.assertEqual(len(orders_p2.context['page_obj'].object_list), 2)

        pending_resp = self.client.get(reverse('manager:orders'), {'status': 'Order Confirmed'})
        self.assertEqual(pending_resp.context['per_page'], 6)
        self.assertEqual(pending_resp.context['total_count'], 3)

        custom_resp = self.client.get(reverse('manager:custom_orders'), {'per_page': 4})
        self.assertEqual(custom_resp.context['per_page'], 4)
        self.assertEqual(custom_resp.context['page_obj'].paginator.num_pages, 3)
        self.assertEqual(len(custom_resp.context['page_obj'].object_list), 4)

        # A-Z filter works on Custom Orders too ('B' -> 4 items for 'Bob Buyer ...')
        custom_b = self.client.get(reverse('manager:custom_orders'), {'alpha': 'B'})
        self.assertEqual(custom_b.context['total_count'], 4)
        self.assertContains(custom_b, 'Bob Buyer')
        self.assertNotContains(custom_b, 'Alice Buyer')


class ManagerFooterEditTests(TestCase):
    """Tests for manager storefront footer editor and reset views."""

    def setUp(self):
        self.staff = User.objects.create_user(
            username='footer_staff', password='secret', is_staff=True
        )
        self.customer = User.objects.create_user(
            username='footer_cust', password='secret', is_staff=False
        )

    def test_footer_edit_requires_staff(self):
        for url in [reverse('manager:footer_edit'), reverse('manager:footer_reset')]:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 302)
            self.assertIn('/manager/login/', resp.url)

        self.client.force_login(self.customer)
        resp = self.client.get(reverse('manager:footer_edit'))
        self.assertEqual(resp.status_code, 302)
        self.assertIn('/manager/login/', resp.url)

    def test_manager_can_edit_all_footer_fields_and_see_on_storefront(self):
        self.client.force_login(self.staff)
        get_resp = self.client.get(reverse('manager:footer_edit'))
        self.assertEqual(get_resp.status_code, 200)
        self.assertContains(get_resp, 'name="brand_name"')
        self.assertContains(get_resp, 'name="instagram_label"')
        self.assertContains(get_resp, 'name="whatsapp_label"')
        self.assertContains(get_resp, 'name="mail_label"')
        self.assertContains(get_resp, 'name="facebook_label"')
        self.assertContains(get_resp, 'name="threads_label"')
        self.assertContains(get_resp, 'name="address_line_1"')
        self.assertContains(get_resp, 'name="copyright_text"')

        payload = {
            'brand_name': 'KAVS LUXURY STUDIO',
            'brand_tagline': 'Bespoke Gifting Redefined',
            'brand_description': 'Handcrafted luxury gifts delivered across India.',
            'col1_title': 'Explore',
            'col1_link1_label': 'All Gifts',
            'col1_link1_url': '/shop/',
            'col2_title': 'Help',
            'col2_link1_label': 'Track Order',
            'col2_link1_url': '/my-orders/',
            'contact_title': 'Studio Address',
            'address_line_1': '42 Heritage Lane',
            'address_line_2': 'Chennai 600001',
            'phone_number': '+91 99999 88888',
            'contact_email': 'hello@kavsluxury.com',
            'opening_hours': 'Daily: 9 AM - 8 PM',
            'extra_note': 'Same-day local delivery',
            'social_title': 'Follow Us',
            'instagram_label': '@kavsluxury_ig',
            'instagram_url': 'https://instagram.com/kavsluxury',
            'whatsapp_label': '+91 99999 88888',
            'whatsapp_url': 'https://wa.me/919999988888',
            'mail_label': 'hello@kavsluxury.com',
            'mail_url': 'mailto:hello@kavsluxury.com',
            'facebook_label': 'Kavs Luxury FB',
            'facebook_url': 'https://facebook.com/kavsluxury',
            'threads_label': '@kavsluxury_threads',
            'threads_url': 'https://threads.net/@kavsluxury',
            'copyright_text': '© 2026 KAVS LUXURY STUDIO',
            'bottom_tagline': 'Crafted in Chennai',
            'bottom_link1_label': 'FAQ',
            'bottom_link1_url': '/faq/',
            'bottom_link2_label': 'Contact',
            'bottom_link2_url': '/contact/',
        }
        post_resp = self.client.post(reverse('manager:footer_edit'), payload)
        self.assertRedirects(post_resp, reverse('manager:footer_edit'))

        footer = FooterSettings.get_solo()
        self.assertEqual(footer.brand_name, 'KAVS LUXURY STUDIO')
        self.assertEqual(footer.threads_label, '@kavsluxury_threads')

        home_resp = self.client.get(reverse('customer:home'))
        self.assertEqual(home_resp.status_code, 200)
        self.assertContains(home_resp, 'KAVS LUXURY STUDIO')
        self.assertContains(home_resp, '@kavsluxury_ig')
        self.assertContains(home_resp, '@kavsluxury_threads')
        self.assertContains(home_resp, 'Kavs Luxury FB')
        self.assertContains(home_resp, 'hello@kavsluxury.com')
        self.assertContains(home_resp, '42 Heritage Lane')
        self.assertContains(home_resp, '© 2026 KAVS LUXURY STUDIO')

    def test_manager_can_reset_footer_defaults(self):
        self.client.force_login(self.staff)
        footer = FooterSettings.get_solo()
        footer.brand_name = 'TEMP NAME'
        footer.save()

        resp = self.client.post(reverse('manager:footer_reset'))
        self.assertRedirects(resp, reverse('manager:footer_edit'))
        restored = FooterSettings.get_solo()
        self.assertEqual(restored.brand_name, 'KAVS GIFT STUDIO')


class ManagerBoxManagementTests(TestCase):
    """Tests for manager category/product management syncing to Build Your Own Box."""

    def setUp(self):
        self.staff = User.objects.create_user(
            username='box_mgr', password='secret', is_staff=True
        )
        self.cat_hampers = Category.objects.create(name='Hampers', slug='hampers')
        self.cat_bouquets = Category.objects.create(name='Bouquets', slug='bouquets')
        self.prod = Product.objects.create(
            category=self.cat_hampers,
            name='Scrunchie Pack',
            slug='scrunchie-pack',
            description='Satin scrunchies',
            price=Decimal('90.00'),
            stock=15,
            is_available=True,
        )

    def test_manager_add_and_edit_product_appears_in_build_your_own_box(self):
        self.client.force_login(self.staff)
        add_resp = self.client.post(
            reverse('manager:product_add'),
            {
                'name': 'Sunflowers Bunch',
                'category': self.cat_bouquets.id,
                'description': 'Bright fresh sunflowers',
                'price': '180.00',
                'discount_price': '160.00',
                'stock': '9',
                'is_available': 'on',
            },
        )
        self.assertRedirects(add_resp, reverse('manager:products'))
        new_prod = Product.objects.get(name='Sunflowers Bunch')
        self.assertEqual(new_prod.final_price, Decimal('160.00'))
        self.assertEqual(new_prod.stock, 9)
        self.assertTrue(new_prod.is_available)

        # Immediately available under Bouquets in Build Your Own Box
        byob_resp = self.client.get(
            reverse('customer:api_box_category_products'), {'category': 'bouquets'}
        )
        names = [p['name'] for p in byob_resp.json()['products']]
        self.assertIn('Sunflowers Bunch', names)

        # Toggle availability hides it from Build Your Own Box
        toggle_resp = self.client.post(
            reverse('manager:product_toggle_availability', args=[new_prod.id])
        )
        self.assertEqual(toggle_resp.status_code, 302)
        new_prod.refresh_from_db()
        self.assertFalse(new_prod.is_available)

        byob_after = self.client.get(
            reverse('customer:api_box_category_products'), {'category': 'bouquets'}
        )
        self.assertEqual(byob_after.json()['products'], [])

    def test_manager_can_assign_existing_products_to_categories(self):
        self.client.force_login(self.staff)
        # Assign via categories page endpoint
        assign_resp = self.client.post(
            reverse('manager:category_assign_products', args=[self.cat_bouquets.id]),
            {'product_ids': [self.prod.id]},
        )
        self.assertRedirects(assign_resp, reverse('manager:categories'))
        self.prod.refresh_from_db()
        self.assertEqual(self.prod.category, self.cat_bouquets)

        # Bulk assign back to Hampers via products page endpoint
        bulk_resp = self.client.post(
            reverse('manager:products_bulk_assign_category'),
            {'ids': [self.prod.id], 'target_category': self.cat_hampers.id},
        )
        self.assertRedirects(bulk_resp, reverse('manager:products'))
        self.prod.refresh_from_db()
        self.assertEqual(self.prod.category, self.cat_hampers)

    def test_manager_can_update_product_item_limit_and_allowed_items(self):
        self.client.force_login(self.staff)
        item_a = Item.objects.create(name='Gift Tag', slug='gift-tag', cost_price=Decimal('15.00'), stock=20)
        item_b = Item.objects.create(name='Mini Candle', slug='mini-candle', cost_price=Decimal('85.00'), stock=12)

        limit_resp = self.client.post(
            reverse('manager:product_update_item_limit', kwargs={'pk': self.prod.id}),
            {'item_limit': '4'},
        )
        self.assertRedirects(limit_resp, reverse('manager:products'))
        self.prod.refresh_from_db()
        self.assertEqual(self.prod.item_limit, 4)

        edit_resp = self.client.post(
            reverse('manager:product_edit', kwargs={'pk': self.prod.id}),
            {
                'category': self.cat_hampers.id,
                'name': self.prod.name,
                'description': self.prod.description,
                'price': str(self.prod.price),
                'discount_price': '',
                'stock': str(self.prod.stock),
                'item_limit': '5',
                'allowed_items_submitted': '1',
                'allowed_items': [str(item_a.id), str(item_b.id)],
                'is_available': 'on',
            },
        )
        self.assertRedirects(edit_resp, reverse('manager:products'))
        self.prod.refresh_from_db()
        self.assertEqual(self.prod.item_limit, 5)
        self.assertEqual(set(self.prod.allowed_items.values_list('id', flat=True)), {item_a.id, item_b.id})

        cust_api = self.client.get(
            reverse('customer:api_box_category_products'),
            {'category': self.cat_hampers.slug},
        )
        self.assertEqual(cust_api.status_code, 200)
        prod_data = next(p for p in cust_api.json()['products'] if p['id'] == self.prod.id)
        self.assertEqual(prod_data['item_limit'], 5)
        self.assertEqual(set(prod_data['allowed_item_ids']), {item_a.id, item_b.id})

    def test_added_subproduct_displays_in_items_page_but_added_item_not_in_subproducts_page(self):
        self.client.force_login(self.staff)

        # 1. Add a SubProduct via manager subproduct endpoint
        sp_resp = self.client.post(
            reverse('manager:add_sub_product'),
            {
                'product': self.prod.id,
                'name': 'Velvet Scrunchie Trio',
                'price': '75.00',
                'discount_price': '60.00',
                'stock': '14',
                'description': 'Soft velvet scrunchie set',
                'extra_features': '3 colors',
            },
        )
        self.assertEqual(sp_resp.status_code, 302)
        added_sp = SubProduct.objects.get(name='Velvet Scrunchie Trio')

        # 2. Add a standalone Item via manager item endpoint
        item_resp = self.client.post(
            reverse('manager:item_add'),
            {
                'name': 'Standalone Tissue Wrap',
                'category': self.cat_hampers.id,
                'description': 'Crisp tissue paper',
                'cost_price': '12.00',
                'stock': '40',
            },
        )
        self.assertRedirects(item_resp, reverse('manager:items'))
        added_item = Item.objects.get(name='Standalone Tissue Wrap')

        # Items page shows BOTH the added SubProduct and the standalone Item
        items_page = self.client.get(reverse('manager:items'))
        self.assertEqual(items_page.status_code, 200)
        self.assertContains(items_page, 'Velvet Scrunchie Trio')
        self.assertContains(items_page, 'Sub Product')
        self.assertContains(items_page, 'Standalone Tissue Wrap')

        # Items autocomplete search also finds the SubProduct
        items_search = self.client.get(reverse('manager:api_items_search'), {'q': 'Velvet'})
        self.assertEqual(items_search.status_code, 200)
        self.assertTrue(
            any(r['name'] == 'Velvet Scrunchie Trio' and r['entry_type'] == 'subproduct' for r in items_search.json()['results'])
        )

        # Sub Products page displays the SubProduct, and does NOT display the standalone Item
        sp_page = self.client.get(reverse('manager:sub_products'))
        self.assertEqual(sp_page.status_code, 200)
        self.assertEqual(
            [sp.name for sp in sp_page.context['sub_products'].object_list],
            ['Velvet Scrunchie Trio'],
        )
        sp_listing_html = sp_page.content.decode('utf-8').split('<!-- Drawer for Add Sub Product -->')[0]
        self.assertIn('Velvet Scrunchie Trio', sp_listing_html)
        self.assertNotIn('Standalone Tissue Wrap', sp_listing_html)
        self.assertFalse(SubProduct.objects.filter(name='Standalone Tissue Wrap').exists())

        # Sub Products search also does NOT return standalone Item
        sp_search = self.client.get(reverse('manager:api_sub_products_search'), {'q': 'Standalone Tissue'})
        self.assertEqual(sp_search.status_code, 200)
        self.assertEqual(sp_search.json()['results'], [])

        # Editing the SubProduct from Items page redirects back to Items page cleanly
        edit_sp_resp = self.client.post(
            reverse('manager:sub_product_edit', kwargs={'pk': added_sp.id}),
            {
                'product': self.prod.id,
                'name': 'Velvet Scrunchie Deluxe',
                'price': '80.00',
                'discount_price': '',
                'stock': '18',
                'description': 'Updated',
                'extra_features': '',
                'next': reverse('manager:items'),
            },
        )
        self.assertRedirects(edit_sp_resp, reverse('manager:items'))
        added_sp.refresh_from_db()
        self.assertEqual(added_sp.name, 'Velvet Scrunchie Deluxe')
        self.assertEqual(added_item.name, 'Standalone Tissue Wrap')
