from decimal import Decimal
from django.db.models import Sum
from products.models import Product
from .models import Cart as DbCart, CartItem


class CartManager:
    """Unified cart manager using DB persistence for authenticated users and Django sessions for guests."""

    SESSION_KEY = 'cart'

    def __init__(self, request):
        self.request = request
        self.session = request.session
        self.user = request.user if getattr(request, 'user', None) and request.user.is_authenticated else None
        if not self.user:
            cart = self.session.get(self.SESSION_KEY)
            if not isinstance(cart, dict):
                cart = {}
                self.session[self.SESSION_KEY] = cart
            self.session_cart = cart

    def _get_db_cart(self):
        cart, _ = DbCart.objects.get_or_create(user=self.user)
        return cart

    def _save_session(self):
        self.session[self.SESSION_KEY] = self.session_cart
        self.session.modified = True

    def add(self, product, quantity=1, override_quantity=False):
        if not product.is_active or product.stock_quantity <= 0:
            return 0, False, f'"{product.name}" is currently out of stock.'

        if self.user:
            db_cart = self._get_db_cart()
            item, created = CartItem.objects.get_or_create(
                cart=db_cart,
                product=product,
                defaults={'quantity': 0},
            )
            current_qty = 0 if created else item.quantity
            target_qty = int(quantity) if override_quantity else current_qty + int(quantity)

            if target_qty < 1:
                item.delete()
                return 0, False, None

            clamped = False
            if target_qty > product.stock_quantity:
                target_qty = product.stock_quantity
                clamped = True

            item.quantity = target_qty
            item.save()
            return target_qty, clamped, None

        product_id = str(product.id)
        current_qty = int(self.session_cart.get(product_id, 0))
        target_qty = int(quantity) if override_quantity else current_qty + int(quantity)

        if target_qty < 1:
            self.remove(product)
            return 0, False, None

        clamped = False
        if target_qty > product.stock_quantity:
            target_qty = product.stock_quantity
            clamped = True

        self.session_cart[product_id] = target_qty
        self._save_session()
        return target_qty, clamped, None

    def update(self, product, quantity):
        return self.add(product, quantity=quantity, override_quantity=True)

    def remove(self, product):
        if self.user:
            db_cart = self._get_db_cart()
            CartItem.objects.filter(cart=db_cart, product=product).delete()
            return

        product_id = str(product.id)
        if product_id in self.session_cart:
            del self.session_cart[product_id]
            self._save_session()

    def clear(self):
        if self.user:
            db_cart = self._get_db_cart()
            db_cart.items.all().delete()
        else:
            self.session_cart = {}
            self._save_session()

    def get_current_quantity(self, product):
        if self.user:
            db_cart = self._get_db_cart()
            item = CartItem.objects.filter(cart=db_cart, product=product).first()
            return item.quantity if item else 0
        return int(self.session_cart.get(str(product.id), 0))

    def get_items_and_total(self):
        items = []
        total_price = Decimal('0.00')
        total_quantity = 0

        if self.user:
            db_cart = self._get_db_cart()
            cart_items = db_cart.items.select_related('product__category').order_by('id')
            for ci in cart_items:
                product = ci.product
                if not product.is_active or product.stock_quantity <= 0 or ci.quantity <= 0:
                    ci.delete()
                    continue
                qty = ci.quantity
                if qty > product.stock_quantity:
                    qty = product.stock_quantity
                    ci.quantity = qty
                    ci.save(update_fields=['quantity'])

                unit_price = product.effective_price
                subtotal = unit_price * qty
                total_price += subtotal
                total_quantity += qty
                items.append({
                    'product': product,
                    'quantity': qty,
                    'unit_price': unit_price,
                    'subtotal': subtotal,
                })
            return items, total_price, total_quantity

        if not self.session_cart:
            return [], Decimal('0.00'), 0

        product_ids = []
        for pid in self.session_cart.keys():
            try:
                product_ids.append(int(pid))
            except (TypeError, ValueError):
                continue

        products = Product.objects.filter(id__in=product_ids, is_active=True).select_related('category')
        products_map = {str(p.id): p for p in products}
        changed = False

        for pid in list(self.session_cart.keys()):
            product = products_map.get(pid)
            if not product or product.stock_quantity <= 0:
                del self.session_cart[pid]
                changed = True
                continue

            qty = int(self.session_cart[pid])
            if qty <= 0:
                del self.session_cart[pid]
                changed = True
                continue

            if qty > product.stock_quantity:
                qty = product.stock_quantity
                self.session_cart[pid] = qty
                changed = True

            unit_price = product.effective_price
            subtotal = unit_price * qty
            total_price += subtotal
            total_quantity += qty
            items.append({
                'product': product,
                'quantity': qty,
                'unit_price': unit_price,
                'subtotal': subtotal,
            })

        if changed:
            self._save_session()

        return items, total_price, total_quantity

    def get_total_quantity(self):
        if self.user:
            db_cart = DbCart.objects.filter(user=self.user).first()
            if not db_cart:
                return 0
            agg = db_cart.items.aggregate(total=Sum('quantity'))
            return int(agg['total'] or 0)
        return sum(int(qty) for qty in self.session_cart.values() if int(qty) > 0)


def merge_session_cart_to_user(request, user):
    session_cart = request.session.get(CartManager.SESSION_KEY)
    if not isinstance(session_cart, dict) or not session_cart:
        return

    db_cart, _ = DbCart.objects.get_or_create(user=user)
    for pid, raw_qty in list(session_cart.items()):
        try:
            product = Product.objects.get(pk=int(pid), is_active=True)
            qty = int(raw_qty)
        except (Product.DoesNotExist, TypeError, ValueError):
            continue

        if product.stock_quantity <= 0 or qty <= 0:
            continue

        item, created = CartItem.objects.get_or_create(
            cart=db_cart,
            product=product,
            defaults={'quantity': 0},
        )
        merged_qty = (0 if created else item.quantity) + qty
        item.quantity = min(product.stock_quantity, merged_qty)
        item.save()

    request.session[CartManager.SESSION_KEY] = {}
    request.session.modified = True
