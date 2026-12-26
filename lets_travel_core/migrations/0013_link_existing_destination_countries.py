from django.db import migrations
from django.utils.text import slugify


def link_existing_destination_countries(apps, schema_editor):
    Country = apps.get_model("lets_travel_core", "Country")
    Destination = apps.get_model("lets_travel_core", "Destination")
    TourPackage = apps.get_model("lets_travel_core", "TourPackage")
    alias = schema_editor.connection.alias
    through = TourPackage.countries.through

    destinations = Destination.objects.using(alias).exclude(country="")
    for destination in destinations.iterator():
        country_name = (destination.country or "").strip()
        if not country_name:
            continue
        country, _ = Country.objects.using(alias).get_or_create(
            name=country_name,
            defaults={"slug": slugify(country_name)},
        )
        if destination.country_record_id is None:
            Destination.objects.using(alias).filter(pk=destination.pk).update(country_record_id=country.pk)
        package_ids = list(
            TourPackage.objects.using(alias)
            .filter(destination_page_id=destination.pk)
            .values_list("pk", flat=True)
        )
        for package_id in package_ids:
            through.objects.using(alias).get_or_create(
                tourpackage_id=package_id,
                country_id=country.pk,
            )


def unlink_migration_country_relations(apps, schema_editor):
    Destination = apps.get_model("lets_travel_core", "Destination")
    TourPackage = apps.get_model("lets_travel_core", "TourPackage")
    alias = schema_editor.connection.alias
    through = TourPackage.countries.through

    destinations = Destination.objects.using(alias).exclude(country_record__isnull=True)
    for destination in destinations.iterator():
        country_id = destination.country_record_id
        package_ids = TourPackage.objects.using(alias).filter(destination_page_id=destination.pk).values_list("pk", flat=True)
        through.objects.using(alias).filter(
            tourpackage_id__in=package_ids,
            country_id=country_id,
        ).delete()
        Destination.objects.using(alias).filter(
            pk=destination.pk,
            country_record_id=country_id,
        ).update(country_record=None)


class Migration(migrations.Migration):
    dependencies = [
        ("lets_travel_core", "0012_country_tourpackage_price_basis_and_more"),
    ]

    operations = [
        migrations.RunPython(link_existing_destination_countries, unlink_migration_country_relations),
    ]
