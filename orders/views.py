from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from accounts.models import UserProfile
from products.models import Product
from .cart import CartManager
from .forms import CheckoutForm
from .models import Order, OrderItem


def _is_ajax(request):
    return request.headers.get('X-Requested-With') == 'XMLHttpRequest'


def _safe_next_redirect(request, fallback='orders:cart_detail'):
    next_url = request.POST.get('next') or request.META.get('HTTP_REFERER')
    if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        return redirect(next_url)
    return redirect(fallback)


def cart_detail(request):
    cart = CartManager(request)
    items, total_price, total_quantity = cart.get_items_and_total()
    return render(
        request,
        'cart.html',
        {
            'cart_items': items,
            'total_price': total_price,
            'total_quantity': total_quantity,
        },
    )


@require_POST
def cart_add(request, product_id):
    product = get_object_or_404(Product, pk=product_id, is_active=True)
    cart = CartManager(request)

    try:
        quantity = int(request.POST.get('quantity', 1))
    except (TypeError, ValueError):
        quantity = 1

    if quantity < 1:
        quantity = 1

    buy_now = request.POST.get('buy_now') == '1'
    new_qty, clamped, error = cart.add(product, quantity=quantity)

    if error:
        if _is_ajax(request):
            return JsonResponse({'ok': False, 'error': error, 'cart_count': cart.get_total_quantity()}, status=400)
        messages.error(request, error)
        return _safe_next_redirect(request, fallback='products:product_list')

    if buy_now:
        if clamped:
            messages.warning(request, f'Adjusted "{product.name}" to maximum available stock ({new_qty}).')
        return redirect('orders:checkout')

    msg = f'Added "{product.name}" to your cart.'
    if clamped:
        msg = f'Updated "{product.name}" to maximum available stock ({new_qty}).'

    if _is_ajax(request):
        return JsonResponse({
            'ok': True,
            'message': msg,
            'quantity': new_qty,
            'cart_count': cart.get_total_quantity(),
        })

    if clamped:
        messages.warning(request, msg)
    else:
        messages.success(request, msg)
    return _safe_next_redirect(request, fallback='orders:cart_detail')


@require_POST
def cart_update(request, product_id):
    product = get_object_or_404(Product, pk=product_id)
    cart = CartManager(request)

    action = request.POST.get('action', '').strip()
    current_qty = cart.get_current_quantity(product)

    if action == 'increase':
        quantity = current_qty + 1
    elif action == 'decrease':
        quantity = current_qty - 1
    else:
        try:
            quantity = int(request.POST.get('quantity', current_qty))
        except (TypeError, ValueError):
            quantity = current_qty

    if quantity <= 0:
        cart.remove(product)
        messages.info(request, f'Removed "{product.name}" from your cart.')
        return redirect('orders:cart_detail')

    new_qty, clamped, error = cart.update(product, quantity)
    if error:
        cart.remove(product)
        messages.error(request, error)
    elif clamped:
        messages.warning(
            request,
            f'Only {product.stock_quantity} unit(s) of "{product.name}" available in stock.',
        )
    else:
        messages.success(request, f'Updated quantity for "{product.name}" to {new_qty}.')

    return redirect('orders:cart_detail')


@require_POST
def cart_remove(request, product_id):
    product = get_object_or_404(Product, pk=product_id)
    cart = CartManager(request)
    cart.remove(product)
    messages.info(request, f'Removed "{product.name}" from your cart.')
    return redirect('orders:cart_detail')


@require_POST
def cart_clear(request):
    cart = CartManager(request)
    cart.clear()
    messages.info(request, 'Your shopping cart has been cleared.')
    return redirect('orders:cart_detail')


@login_required
def checkout_view(request):
    cart = CartManager(request)
    items, total_price, total_quantity = cart.get_items_and_total()

    if not items:
        messages.warning(request, 'Your shopping cart is empty. Add items before checking out.')
        return redirect('products:product_list')

    profile, _ = UserProfile.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        form = CheckoutForm(request.POST)
        if form.is_valid():
            try:
                with transaction.atomic():
                    product_ids = [item['product'].id for item in items]
                    locked_products = {
                        p.id: p
                        for p in Product.objects.select_for_update().filter(
                            id__in=product_ids,
                            is_active=True,
                        )
                    }

                    verified_items = []
                    server_total = Decimal('0.00')

                    for item in items:
                        product = locked_products.get(item['product'].id)
                        qty = item['quantity']
                        if not product or product.stock_quantity < qty:
                            available = product.stock_quantity if product else 0
                            raise ValueError(
                                f'Insufficient stock for "{item["product"].name}". Available: {available}.'
                            )

                        unit_price = product.effective_price
                        subtotal = unit_price * qty
                        server_total += subtotal
                        verified_items.append((product, qty, unit_price, subtotal))

                    order = Order.objects.create(
                        user=request.user,
                        full_name=form.cleaned_data['full_name'].strip(),
                        phone=form.cleaned_data['phone'].strip(),
                        email=form.cleaned_data['email'].strip(),
                        address=form.cleaned_data['address'].strip(),
                        city=form.cleaned_data['city'].strip(),
                        state=form.cleaned_data['state'].strip(),
                        postal_code=form.cleaned_data['postal_code'].strip(),
                        total_amount=server_total,
                        status=Order.STATUS_PENDING,
                        payment_method=Order.PAYMENT_COD,
                    )

                    for product, qty, unit_price, subtotal in verified_items:
                        OrderItem.objects.create(
                            order=order,
                            product=product,
                            product_name=product.name,
                            quantity=qty,
                            price_at_purchase=unit_price,
                            subtotal=subtotal,
                        )
                        product.stock_quantity -= qty
                        product.sales_count += qty
                        product.save(update_fields=['stock_quantity', 'sales_count'])

                    if not profile.address:
                        profile.phone = order.phone
                        profile.address = order.address
                        profile.city = order.city
                        profile.state = order.state
                        profile.postal_code = order.postal_code
                        profile.save()

                    cart.clear()

                messages.success(request, f'Order {order.order_number} has been placed successfully!')
                return redirect('orders:order_confirmation', order_number=order.order_number)

            except ValueError as exc:
                messages.error(request, str(exc))
                return redirect('orders:cart_detail')
        else:
            messages.error(request, 'Please complete all required delivery fields.')
    else:
        form = CheckoutForm(
            initial={
                'full_name': request.user.get_full_name() or request.user.username,
                'email': request.user.email,
                'phone': profile.phone,
                'address': profile.address,
                'city': profile.city,
                'state': profile.state,
                'postal_code': profile.postal_code,
            }
        )

    return render(
        request,
        'checkout.html',
        {
            'form': form,
            'cart_items': items,
            'total_price': total_price,
            'total_quantity': total_quantity,
        },
    )


@login_required
def order_confirmation(request, order_number):
    order = get_object_or_404(
        Order.objects.prefetch_related('items__product'),
        order_number=order_number,
        user=request.user,
    )
    return render(request, 'order_confirmation.html', {'order': order})
