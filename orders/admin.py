from django.contrib import admin
from .models import Cart, CartItem, Order, OrderItem


class CartItemInline(admin.TabularInline):
    model = CartItem
    extra = 0


@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ('user', 'updated_at')
    inlines = [CartItemInline]


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ('product', 'product_name', 'quantity', 'price_at_purchase', 'subtotal')
    can_delete = False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        'order_number',
        'user',
        'full_name',
        'total_amount',
        'status',
        'payment_method',
        'created_at',
    )
    list_filter = ('status', 'payment_method', 'created_at')
    list_editable = ('status',)
    search_fields = ('order_number', 'user__username', 'full_name', 'email', 'phone')
    readonly_fields = ('order_number', 'user', 'total_amount', 'payment_method', 'created_at', 'updated_at')
    inlines = [OrderItemInline]
    ordering = ('-created_at',)
