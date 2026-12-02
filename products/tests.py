from decimal import Decimal
from django.test import TestCase
from django.urls import reverse
from .models import Category, Product


class ProductStorefrontTests(TestCase):
    def setUp(self):
        self.cat_audio = Category.objects.create(
            name='Electronics & Audio',
            description='Wireless audio gear',
        )
        self.cat_home = Category.objects.create(
            name='Home & Living',
            description='Ceramic decor',
        )
        self.headphones = Product.objects.create(
            category=self.cat_audio,
            name='Aura Wireless Headphones',
            description='Noise canceling studio audio',
            price=Decimal('200.00'),
            discount_price=Decimal('160.00'),
            stock_quantity=10,
            rating=Decimal('4.9'),
            review_count=50,
            sales_count=120,
            is_featured=True,
        )
        self.vase = Product.objects.create(
            category=self.cat_home,
            name='Travertine Vase',
            description='Matte ceramic decor',
            price=Decimal('80.00'),
            stock_quantity=0,
            rating=Decimal('4.5'),
            review_count=12,
            sales_count=40,
            is_featured=False,
        )

    def test_homepage_and_footer_pages(self):
        for route in ('products:home', 'products:support', 'products:privacy_policy', 'products:terms'):
            res = self.client.get(reverse(route))
            self.assertEqual(res.status_code, 200)

        home_res = self.client.get(reverse('products:home'))
        self.assertContains(home_res, 'Aura Wireless Headphones')
        self.assertContains(home_res, 'Electronics &amp; Audio')

    def test_search_filters_sorting_and_pagination(self):
        url = reverse('products:product_list')
        # Search by category name
        res = self.client.get(url, {'q': 'Home'})
        self.assertContains(res, 'Travertine Vase')
        self.assertNotContains(res, 'Aura Wireless Headphones')

        # Combined in_stock + featured filter
        res = self.client.get(url, {'in_stock': '1', 'featured': '1'})
        self.assertContains(res, 'Aura Wireless Headphones')
        self.assertNotContains(res, 'Travertine Vase')

        # Highest rated sort
        res = self.client.get(url, {'sort': 'highest_rated'})
        products = list(res.context['products'])
        self.assertEqual(products[0], self.headphones)

        # Effective price range filter (headphones effective price is 160)
        res = self.client.get(url, {'min_price': '150', 'max_price': '170'})
        self.assertContains(res, 'Aura Wireless Headphones')
        self.assertNotContains(res, 'Travertine Vase')

    def test_product_detail_by_id_and_related_products(self):
        second_audio = Product.objects.create(
            category=self.cat_audio,
            name='Wireless Speaker',
            description='Compact speaker',
            price=Decimal('120.00'),
            stock_quantity=5,
        )
        res = self.client.get(reverse('products:product_detail', kwargs={'pk': self.headphones.pk}))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'Aura Wireless Headphones')
        self.assertContains(res, '50 reviews')
        self.assertIn(second_audio, res.context['related_products'])
        self.assertNotIn(self.headphones, res.context['related_products'])
