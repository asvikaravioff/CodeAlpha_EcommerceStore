from django import forms


class CheckoutForm(forms.Form):
    full_name = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={'placeholder': 'Full name'}),
    )
    phone = forms.CharField(
        max_length=30,
        widget=forms.TextInput(attrs={'placeholder': 'Phone number'}),
    )
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={'placeholder': 'Email address'}),
    )
    address = forms.CharField(
        max_length=255,
        widget=forms.TextInput(attrs={'placeholder': 'Street address, apartment, suite'}),
    )
    city = forms.CharField(
        max_length=100,
        widget=forms.TextInput(attrs={'placeholder': 'City'}),
    )
    state = forms.CharField(
        max_length=100,
        widget=forms.TextInput(attrs={'placeholder': 'State / Province'}),
    )
    postal_code = forms.CharField(
        max_length=20,
        widget=forms.TextInput(attrs={'placeholder': 'Postal / ZIP code'}),
    )
