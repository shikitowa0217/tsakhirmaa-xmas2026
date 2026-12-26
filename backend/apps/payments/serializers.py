from rest_framework import serializers

from .models import QPayInvoice


class QPayInvoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = QPayInvoice
        fields = ["amount", "surcharge", "qr_image", "short_url", "bank_links"]
