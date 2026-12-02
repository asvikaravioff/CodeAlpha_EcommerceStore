from decimal import Decimal
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from products.models import Category, Product
from .models import Cart, Order


class DualCartAndCheckoutTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='buyer',
            email='buyer@example.com',
            password='StrongPassword123!',
            first_name='Maya',
            last_name='Lin',
        )
        self.category = Category.objects.create(name='Decor')
        self.product = Product.objects.create(
            category=self.category,
            name='Alabaster Vessel',
            description='Natural stone vessel',
            price=Decimal('120.00'),
            discount_price=Decimal('90.00'),
            stock_quantity=4,
        )

    def test_guest_cart_add_update_clear_and_merge_on_login(self):
        add_url = reverse('orders:cart_add', kwargs={'product_id': self.product.id})
        self.client.post(add_url, {'quantity': 2})

        cart_res = self.client.get(reverse('orders:cart_detail'))
        self.assertEqual(cart_res.context['total_quantity'], 2)
        self.assertEqual(cart_res.context['total_price'], Decimal('180.00'))

        # Logging in merges guest session cart into DB-backed Cart
        self.client.post(
            reverse('accounts:login'),
            {'identifier': 'buyer', 'password': 'StrongPassword123!'},
        )
        db_cart = Cart.objects.get(user=self.user)
        self.assertEqual(db_cart.items.get(product=self.product).quantity, 2)

        # Clear cart empties DB cart
        self.client.post(reverse('orders:cart_clear'))
        self.assertEqual(db_cart.items.count(), 0)

    def test_buy_now_and_atomic_checkout(self):
        self.client.login(username='buyer', password='StrongPassword123!')
        res_buy = self.client.post(
            reverse('orders:cart_add', kwargs={'product_id': self.product.id}),
            {'quantity': 2, 'buy_now': '1'},
        )
        self.assertRedirects(res_buy, reverse('orders:checkout'))

        res_order = self.client.post(
            reverse('orders:checkout'),
            {
                'full_name': 'Maya Lin',
                'phone': '555-0100',
                'email': 'buyer@example.com',
                'address': '100 Gallery Way',
                'city': 'Austin',
                'state': 'TX',
                'postal_code': '78701',
                'total_amount': '1.00',
            },
        )
        order = Order.objects.get(user=self.user)
        self.assertRedirects(
            res_order,
            reverse('orders:order_confirmation', kwargs={'order_number': order.order_number}),
        )
        self.assertEqual(order.total_amount, Decimal('180.00'))

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 2)
        self.assertEqual(self.product.sales_count, 2)

        cart_res = self.client.get(reverse('orders:cart_detail'))
        self.assertEqual(cart_res.context['total_quantity'], 0)
