from django import forms

from core.validators import validate_phone, normalize_phone

from .models import Order


class CheckoutForm(forms.Form):
    full_name = forms.CharField(max_length=120, widget=forms.TextInput(attrs={"autocomplete": "name", "placeholder": "e.g. Ama Mensah"}))
    phone = forms.CharField(max_length=30, validators=[validate_phone],
                            widget=forms.TextInput(attrs={"type": "tel", "inputmode": "tel", "autocomplete": "tel", "placeholder": "024 123 4567"}))
    email = forms.EmailField(required=False, label="Email address (optional)",
                             widget=forms.EmailInput(attrs={"autocomplete": "email", "placeholder": "you@example.com"}))
    delivery_method = forms.ChoiceField(choices=Order.DeliveryMethod.choices, widget=forms.RadioSelect,
                                        initial=Order.DeliveryMethod.DELIVERY)
    delivery_address = forms.CharField(max_length=255, required=False, label="Delivery address",
                                       widget=forms.TextInput(attrs={"autocomplete": "street-address", "placeholder": "House number, street, landmark"}))
    city = forms.CharField(max_length=100, required=False, label="City or town",
                           widget=forms.TextInput(attrs={"autocomplete": "address-level2", "placeholder": "e.g. Accra"}))
    delivery_instructions = forms.CharField(required=False, label="Additional delivery instructions (optional)",
                                            widget=forms.Textarea(attrs={"rows": 3, "placeholder": "Best time to call, nearby landmark, etc."}))
    payment_method = forms.ChoiceField(choices=Order.PaymentMethod.choices, widget=forms.RadioSelect,
                                       initial=Order.PaymentMethod.ON_DELIVERY)

    def clean(self):
        data = super().clean()
        if data.get("delivery_method") == Order.DeliveryMethod.DELIVERY:
            if not data.get("delivery_address", "").strip():
                self.add_error("delivery_address", "Please enter your delivery address.")
            if not data.get("city", "").strip():
                self.add_error("city", "Please enter your city or town.")
        elif data.get("delivery_method") == Order.DeliveryMethod.PICKUP:
            if data.get("payment_method") == Order.PaymentMethod.ON_DELIVERY:
                self.add_error("payment_method", "For pick-up orders please choose 'Pay at the clinic' or WhatsApp.")
        return data


class OrderTrackForm(forms.Form):
    reference = forms.CharField(max_length=20, label="Order reference",
                                widget=forms.TextInput(attrs={"placeholder": "ADH-XXXXXXXX", "autocapitalize": "characters"}))
    phone = forms.CharField(max_length=30, label="Phone number used for the order",
                            widget=forms.TextInput(attrs={"type": "tel", "inputmode": "tel", "placeholder": "024 123 4567"}))

    def clean_reference(self):
        return self.cleaned_data["reference"].strip().upper()

    def clean_phone(self):
        return normalize_phone(self.cleaned_data["phone"])
