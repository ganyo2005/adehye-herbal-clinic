from django import forms

from .models import ContactMessage
from .recaptcha import ReCaptchaField, recaptcha_enabled
from .validators import validate_phone


class ContactForm(forms.ModelForm):
    # Simple spam trap: real people leave this hidden field empty.
    website = forms.CharField(required=False, widget=forms.TextInput(attrs={"autocomplete": "off", "tabindex": "-1"}))

    class Meta:
        model = ContactMessage
        fields = ["name", "phone", "email", "subject", "message"]
        widgets = {
            "name": forms.TextInput(attrs={"autocomplete": "name", "placeholder": "Your full name"}),
            "phone": forms.TextInput(attrs={"type": "tel", "inputmode": "tel", "autocomplete": "tel", "placeholder": "024 123 4567"}),
            "email": forms.EmailInput(attrs={"autocomplete": "email", "placeholder": "you@example.com"}),
            "subject": forms.TextInput(attrs={"placeholder": "How can we help?"}),
            "message": forms.Textarea(attrs={"rows": 5, "placeholder": "Write your message"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Only ask for the checkbox when keys are configured (see settings.py).
        if recaptcha_enabled():
            self.fields["captcha"] = ReCaptchaField()

    def clean_phone(self):
        phone = self.cleaned_data.get("phone", "").strip()
        if phone:
            validate_phone(phone)
        return phone

    def clean(self):
        data = super().clean()
        if data.get("website"):
            raise forms.ValidationError("Your message could not be sent.")
        if not data.get("phone") and not data.get("email"):
            raise forms.ValidationError("Please give a phone number or an email address so we can reply.")
        return data
