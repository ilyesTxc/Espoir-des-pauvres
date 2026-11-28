from django.db import migrations, models


def give_references_to_existing_offers(apps, schema_editor):
    """Existing offers get a reference too: oldest first, a number per year of the reception date,
    and the counters are left where the next new offer continues."""
    Offer = apps.get_model("app", "Offer")
    ReferenceCounter = apps.get_model("app", "ReferenceCounter")
    last = {}
    for offer in Offer.objects.order_by("reception_date", "pk"):
        year = offer.reception_date.year
        last[year] = last.get(year, 0) + 1
        offer.reference = f"O-{year}-{last[year]:03d}"
        offer.save(update_fields=["reference"])
    for year, value in last.items():
        ReferenceCounter.objects.update_or_create(
            name=f"offer-{year}", defaults={"last_value": value}
        )


class Migration(migrations.Migration):
    dependencies = [
        ("app", "0008_items_history_stock"),
    ]

    operations = [
        # 1. add the column empty, 2. fill it for the existing offers, 3. make it required and unique
        migrations.AddField(
            model_name="offer",
            name="reference",
            field=models.CharField(editable=False, max_length=20, null=True),
        ),
        migrations.RunPython(give_references_to_existing_offers, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="offer",
            name="reference",
            field=models.CharField(editable=False, max_length=20, unique=True),
        ),
    ]
