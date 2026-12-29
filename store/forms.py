from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import Order


class RegisterForm(UserCreationForm):
    email = forms.EmailField(required=True)
    first_name = forms.CharField(max_length=30, required=True, label="Full name")

    class Meta:
        model = User
        fields = ["first_name", "username", "email", "password1", "password2"]


class CheckoutForm(forms.Form):
    full_name = forms.CharField(max_length=120, label="Name")
    phone = forms.CharField(max_length=20, label="Mobile number")
    address = forms.CharField(widget=forms.Textarea(attrs={"rows": 3}), label="House / street address")
    village = forms.CharField(max_length=120)
    district = forms.CharField(max_length=120)
    pincode = forms.CharField(max_length=10, label="PIN code")
    payment_method = forms.ChoiceField(choices=Order.PaymentMethod.choices, widget=forms.RadioSelect)

    def clean_phone(self):
        phone = self.cleaned_data["phone"].strip()
        digits = "".join(character for character in phone if character.isdigit())
        if len(digits) < 10 or len(digits) > 13:
            raise forms.ValidationError("Enter a valid phone number.")
        return phone

    def clean_pincode(self):
        pincode = self.cleaned_data["pincode"].strip()
        if not pincode.isdigit() or len(pincode) != 6:
            raise forms.ValidationError("Enter a valid 6-digit PIN code.")
        return pincode
