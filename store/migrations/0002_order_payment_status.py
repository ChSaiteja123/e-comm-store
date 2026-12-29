from django.db import migrations, models


def mark_existing_upi_orders_pending(apps, schema_editor):
    Order = apps.get_model("store", "Order")
    Order.objects.filter(payment_method="upi").update(payment_status="pending")


def reverse_upi_payment_status(apps, schema_editor):
    Order = apps.get_model("store", "Order")
    Order.objects.filter(payment_method="upi").update(payment_status="cod_due")


class Migration(migrations.Migration):

    dependencies = [
        ("store", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="order",
            name="payment_status",
            field=models.CharField(
                choices=[
                    ("cod_due", "Cash due on delivery"),
                    ("pending", "Awaiting demo payment"),
                    ("demo_paid", "Demo payment successful"),
                    ("failed", "Demo payment failed"),
                ],
                default="cod_due",
                max_length=12,
            ),
        ),
        migrations.RunPython(mark_existing_upi_orders_pending, reverse_upi_payment_status),
    ]
