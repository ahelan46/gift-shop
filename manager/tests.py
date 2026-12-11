from decimal import Decimal
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from customer.models import Category, Item, Order, OrderItem, Product, SubProduct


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
