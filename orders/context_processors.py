from orders.cart import CartManager


def cart_processor(request):
    cart = CartManager(request)
    return {
        'cart_item_count': cart.get_total_quantity(),
    }
