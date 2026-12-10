from decimal import Decimal
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from customer.models import Category, Item, Product, SubProduct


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
