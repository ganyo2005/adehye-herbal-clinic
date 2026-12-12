"""
Online payments – NOT ACTIVE YET.

The shop currently offers only offline payment options (pay on delivery,
pay at the clinic, arrange via WhatsApp). Staff mark orders as "Paid" in
Django Admin once money is received.

To add Paystack or Hubtel (MTN Mobile Money, Telecel Cash, bank cards) later:

1. Create an account with the provider and obtain test + live API keys.
   Store them in environment variables, never in the code.
2. Implement a class below with:
     - initialize_payment(order) -> redirect URL / checkout payload
     - verify_payment(reference) -> True/False (always verify on the server)
     - a webhook view that verifies the provider's signature and then sets
       order.payment_status = PAID and order.payment_reference.
3. Add the new choice to Order.PaymentMethod and to CheckoutForm.
4. Test thoroughly in the provider's test mode before enabling it.

Amounts must be sent in pesewas (GH₵ × 100) as integers, currency "GHS".
"""

ONLINE_PAYMENTS_ENABLED = False


def amount_in_pesewas(amount):
    from decimal import Decimal
    return int((Decimal(amount) * 100).quantize(Decimal("1")))


class PaymentGateway:
    """Interface for a future gateway integration."""

    def initialize_payment(self, order):
        raise NotImplementedError("Online payments are not enabled yet.")

    def verify_payment(self, reference):
        raise NotImplementedError("Online payments are not enabled yet.")
