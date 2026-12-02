from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from orders.cart import merge_session_cart_to_user
from orders.models import Order
from .forms import LoginForm, ProfileEditForm, RegisterForm
from .models import UserProfile


def _split_full_name(full_name):
    parts = full_name.strip().split(None, 1)
    first_name = parts[0] if parts else ''
    last_name = parts[1] if len(parts) > 1 else ''
    return first_name, last_name


def register_view(request):
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')

    next_url = request.GET.get('next') or request.POST.get('next') or ''

    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            first_name, last_name = _split_full_name(form.cleaned_data['full_name'])
            user = User.objects.create_user(
                username=form.cleaned_data['username'],
                email=form.cleaned_data['email'],
                password=form.cleaned_data['password'],
                first_name=first_name,
                last_name=last_name,
            )
            merge_session_cart_to_user(request, user)
            login(request, user)
            messages.success(request, f'Welcome to Aura Store, {user.get_full_name() or user.username}!')
            if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
                return redirect(next_url)
            return redirect('accounts:dashboard')
        messages.error(request, 'Please correct the errors below.')
    else:
        form = RegisterForm()

    return render(request, 'accounts/register.html', {'form': form, 'next': next_url})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')

    next_url = request.GET.get('next') or request.POST.get('next') or ''

    if request.method == 'POST':
        form = LoginForm(request.POST)
        if form.is_valid():
            identifier = form.cleaned_data['identifier'].strip()
            password = form.cleaned_data['password']
            user_obj = User.objects.filter(
                Q(username__iexact=identifier) | Q(email__iexact=identifier)
            ).first()
            user = None
            if user_obj is not None:
                user = authenticate(request, username=user_obj.username, password=password)

            if user is not None:
                merge_session_cart_to_user(request, user)
                login(request, user)
                messages.success(request, f'Welcome back, {user.get_full_name() or user.username}.')
                if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
                    return redirect(next_url)
                return redirect('accounts:dashboard')

            messages.error(request, 'Invalid username/email or password.')
    else:
        form = LoginForm()

    return render(request, 'accounts/login.html', {'form': form, 'next': next_url})


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, 'You have been signed out.')
    return redirect('products:home')


@login_required
def dashboard_view(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    orders = Order.objects.filter(user=request.user).prefetch_related('items__product')
    return render(
        request,
        'accounts/dashboard.html',
        {
            'profile': profile,
            'orders': orders,
        },
    )


@login_required
def edit_profile_view(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if request.method == 'POST':
        form = ProfileEditForm(request.POST, user=request.user)
        if form.is_valid():
            first_name, last_name = _split_full_name(form.cleaned_data['full_name'])
            request.user.first_name = first_name
            request.user.last_name = last_name
            request.user.email = form.cleaned_data['email']
            request.user.save()

            profile.phone = form.cleaned_data['phone'].strip()
            profile.address = form.cleaned_data['address'].strip()
            profile.city = form.cleaned_data['city'].strip()
            profile.state = form.cleaned_data['state'].strip()
            profile.postal_code = form.cleaned_data['postal_code'].strip()
            profile.save()

            messages.success(request, 'Your profile has been updated.')
            return redirect('accounts:dashboard')
        messages.error(request, 'Please correct the errors below.')
    else:
        form = ProfileEditForm(
            user=request.user,
            initial={
                'full_name': request.user.get_full_name() or request.user.username,
                'email': request.user.email,
                'phone': profile.phone,
                'address': profile.address,
                'city': profile.city,
                'state': profile.state,
                'postal_code': profile.postal_code,
            },
        )

    return render(request, 'accounts/edit_profile.html', {'form': form})


@login_required
def order_detail_view(request, order_number):
    order = get_object_or_404(
        Order.objects.prefetch_related('items__product'),
        order_number=order_number,
        user=request.user,
    )
    return render(request, 'accounts/order_detail.html', {'order': order})
