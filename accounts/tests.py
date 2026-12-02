from decimal import Decimal
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from orders.models import Order, OrderItem
from products.models import Category, Product


class AccountAuthAndAuthorizationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='claire',
            email='claire@example.com',
            password='StrongPassword123!',
            first_name='Claire',
            last_name='Laurent',
        )
        self.other_user = User.objects.create_user(
            username='julian',
            email='julian@example.com',
            password='StrongPassword123!',
        )
        category = Category.objects.create(name='Lighting')
        self.product = Product.objects.create(
            category=category,
            name='Brass Lamp',
            description='Desk lamp',
            price=Decimal('150.00'),
            stock_quantity=8,
        )
        self.other_order = Order.objects.create(
            user=self.other_user,
            full_name='Julian Vance',
            phone='555-0199',
            email='julian@example.com',
            address='123 Mercer St',
            city='New York',
            state='NY',
            postal_code='10012',
            total_amount=Decimal('150.00'),
        )
        OrderItem.objects.create(
            order=self.other_order,
            product=self.product,
            product_name=self.product.name,
            quantity=1,
            price_at_purchase=Decimal('150.00'),
            subtotal=Decimal('150.00'),
        )

    def test_register_and_duplicate_email_prevention(self):
        res_dup = self.client.post(
            reverse('accounts:register'),
            {
                'full_name': 'Elena Rostova',
                'email': 'claire@example.com',
                'username': 'elena',
                'password': 'StrongPassword123!',
                'confirm_password': 'StrongPassword123!',
            },
        )
        self.assertEqual(res_dup.status_code, 200)
        self.assertFalse(User.objects.filter(username='elena').exists())

        res_ok = self.client.post(
            reverse('accounts:register'),
            {
                'full_name': 'Elena Rostova',
                'email': 'elena@example.com',
                'username': 'elena',
                'password': 'StrongPassword123!',
                'confirm_password': 'StrongPassword123!',
            },
        )
        self.assertRedirects(res_ok, reverse('accounts:dashboard'))

    def test_login_with_email_and_order_ownership(self):
        res = self.client.post(
            reverse('accounts:login'),
            {'identifier': 'claire@example.com', 'password': 'StrongPassword123!'},
        )
        self.assertRedirects(res, reverse('accounts:dashboard'))

        res_forbidden = self.client.get(
            reverse('accounts:order_detail', kwargs={'order_number': self.other_order.order_number})
        )
        self.assertEqual(res_forbidden.status_code, 404)
