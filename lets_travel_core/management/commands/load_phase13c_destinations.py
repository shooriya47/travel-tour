from datetime import date

from django.core.management.base import BaseCommand
from django.db import transaction

from lets_travel_core.models import (
    Country,
    CountryContentSource,
    Destination,
    DestinationContentSource,
    DestinationHighlight,
)


REVIEWED_ON = date(2026, 12, 23)

COUNTRIES = [
    ("pakistan", "Pakistan", "PK", "Pakistan", "https://tourism.gov.pk/", "Pakistan Tourism Development Corporation"),
    ("united-arab-emirates", "United Arab Emirates", "AE", "Middle East", "https://www.visitdubai.com/en/travel-trade/explore-dubai/about-dubai", "Visit Dubai"),
    ("turkiye", "Türkiye", "TR", "Türkiye", "https://goturkiye.com/", "GoTürkiye"),
    ("malaysia", "Malaysia", "MY", "Southeast Asia", "https://www.malaysia.travel/", "Tourism Malaysia"),
    ("thailand", "Thailand", "TH", "Southeast Asia", "https://www.tourismthailand.org/", "Tourism Authority of Thailand"),
    ("azerbaijan", "Azerbaijan", "AZ", "Caucasus", "https://azerbaijan.travel/", "Azerbaijan Tourism Board"),
    ("uzbekistan", "Uzbekistan", "UZ", "Central Asia", "https://uzbekistan.travel/en/", "Uzbekistan Tourism"),
    ("saudi-arabia", "Saudi Arabia", "SA", "Middle East", "https://www.visitsaudi.com/en", "Visit Saudi"),
]

# Writing rules for this copy:
# - `short` appears on cards: one complete sentence, about 65 characters or fewer.
# - Write for travellers. Do not name the source ("Visit Saudi says...") in the text;
#   the publisher and URL are stored separately and shown as a link.
# - Do not claim a tour, supplier, price or availability.
# To update a database that already holds the older text, run refresh_destination_copy.
DESTINATIONS = [
    dict(slug="hunza", name="Hunza", country="Pakistan", country_slug="pakistan", city="Hunza", region="pakistan", region_label="Gilgit-Baltistan", category="mountains", short="Karakoram peaks, restored hill forts and turquoise Attabad Lake.", description="Hunza is a mountain valley in Gilgit-Baltistan, framed by the high peaks of the Karakoram. Travellers come for the restored Altit and Baltit forts, the turquoise water of Attabad Lake, and the villages of Passu and Gulmit further up the valley.", url="https://visitgilgitbaltistan.gov.pk/public/district/id/8", publisher="Government of Gilgit-Baltistan Tourism Department", highlight=("Altit and Baltit forts", "Two restored hill forts looking out over the Hunza valley.")),
    dict(slug="skardu", name="Skardu", country="Pakistan", country_slug="pakistan", city="Skardu", region="pakistan", region_label="Gilgit-Baltistan", category="mountains", short="Baltistan's lakes, hill forts and high-altitude cold desert.", description="Skardu is the main town of Baltistan in Gilgit-Baltistan. Popular stops include Kharpocho Fort, the carvings at Manthal Rock, Sadpara and Kachura lakes, and the Katpana cold desert.", url="https://www.visitgilgitbaltistan.gov.pk/public/index.php/district/id/3", publisher="Government of Gilgit-Baltistan Tourism Department", highlight=("Kharpocho Fort and Manthal Rock", "A hilltop fort above the town, and a rock face carved with Buddhist figures.")),
    dict(slug="fairy-meadows", name="Fairy Meadows", country="Pakistan", country_slug="pakistan", city="Diamer District", region="pakistan", region_label="Gilgit-Baltistan", category="adventure", short="An alpine meadow facing the north side of Nanga Parbat.", description="Fairy Meadows, known locally as Joot, is a high meadow in Diamer District near the Raikot valley. Pine forest and open grassland look straight towards Nanga Parbat.", url="https://e-tourism.visitgilgitbaltistan.gov.pk/tourist-destinations/fairymeadows", publisher="Tourism Department, Gilgit-Baltistan", highlight=("Nanga Parbat setting", "The meadow lies below the mountain's north face.")),
    dict(slug="naran-kaghan", name="Naran & Kaghan", country="Pakistan", country_slug="pakistan", city="Kaghan Valley", region="pakistan", region_label="Khyber Pakhtunkhwa", category="nature", short="River valley scenery, with Lake Saif ul Malook close to Naran.", description="Kaghan Valley runs through the mountains of Khyber Pakhtunkhwa, with the town of Naran in its upper reaches. Naran is the usual base for visiting Lake Saif ul Malook.", url="https://tourism.gov.pk/publications/Kaghan%20Booklet.pdf", publisher="Pakistan Tourism Development Corporation / Tourism Corporation Khyber Pakhtunkhwa", highlight=("Lake Saif ul Malook", "A mountain lake and the best-known excursion from Naran.")),
    dict(slug="swat", name="Swat", country="Pakistan", country_slug="pakistan", city="Swat Valley", region="pakistan", region_label="Khyber Pakhtunkhwa", category="nature", short="Green river valleys, mountain lakes and centuries of heritage.", description="Swat Valley follows the upper Swat River through Khyber Pakhtunkhwa. Ushu, Malam Jabba and Mahodand Lake are among its best-known places.", url="https://tourism.gov.pk/publications/northern_pak_guidemap.pdf", publisher="Pakistan Tourism Development Corporation", highlight=("Ushu, Malam Jabba and Mahodand Lake", "Forest, mountain slopes and a high lake, all within the Swat area.")),
    dict(slug="neelum-valley", name="Neelum Valley", country="Pakistan", country_slug="pakistan", city="Neelum Valley", region="pakistan", region_label="Azad Jammu and Kashmir", category="nature", short="Forested hills and riverside villages in Azad Jammu and Kashmir.", description="Neelum Valley follows the Neelum River north and northeast of Muzaffarabad in Azad Jammu and Kashmir. Expect wooded mountainsides, river views and small settlements along the way.", url="https://ajkcs.gov.pk/Tour_NeeVal.aspx", publisher="Government of Azad Jammu and Kashmir", highlight=("Neelum River valley", "River scenery, wooded hills and villages along the length of the valley.")),
    dict(slug="murree-galiyat", name="Murree & Galiyat", country="Pakistan", country_slug="pakistan", city="Murree and Galiyat", region="pakistan", region_label="Punjab and Khyber Pakhtunkhwa", category="nature", short="Hill-station escapes among the green slopes near Islamabad.", description="Murree and the neighbouring Galiyat hills are mountain retreats within reach of Islamabad. Murree and Patriata are among the most popular stops for families.", url="https://tourism.punjab.gov.pk/murree-and-gallies", publisher="Tourism, Archaeology and Museums Department, Government of Punjab", highlight=("Murree and Patriata", "Two popular hill destinations in the Murree area.")),
    dict(slug="lahore", name="Lahore", country="Pakistan", country_slug="pakistan", city="Lahore", region="pakistan", region_label="Punjab", category="culture", short="Mughal landmarks, the Walled City and a lively cultural scene.", description="Lahore is the capital of Punjab and one of Pakistan's great historic cities. Its Walled City brings together old gateways, mosques, bazaars and restored heritage streets.", url="https://walledcitylahore.gop.pk/", publisher="Walled City of Lahore Authority", highlight=("Walled City of Lahore", "The historic heart of Lahore, with its old gates, bazaars and monuments.")),
    dict(slug="dubai", name="Dubai", country="United Arab Emirates", country_slug="united-arab-emirates", city="Dubai", region="international", region_label="United Arab Emirates", category="city", short="A modern skyline, desert landscapes, beaches and historic souks.", description="Dubai pairs a skyline of modern towers with older quarters along Dubai Creek. Visitors can combine beaches, shopping, desert scenery and traditional souks in a single stay.", url="https://www.visitdubai.com/en/travel-trade/explore-dubai/about-dubai", publisher="Visit Dubai", highlight=("Dubai Creek and the souks", "The city's older trading quarter, with traditional markets on both sides of the creek.")),
    dict(slug="abu-dhabi", name="Abu Dhabi", country="United Arab Emirates", country_slug="united-arab-emirates", city="Abu Dhabi", region="international", region_label="United Arab Emirates", category="culture", short="The Corniche waterfront, palaces and cultural landmarks.", description="Abu Dhabi is the capital of the United Arab Emirates. Its Corniche waterfront is close to cultural and heritage places including Qasr Al Hosn, Qasr Al Watan and the Heritage Village.", url="https://visitabudhabi.ae/en/where-to-go/marinas-waterfronts/corniche", publisher="Experience Abu Dhabi", highlight=("Corniche and nearby landmarks", "A long waterfront with Qasr Al Hosn, Qasr Al Watan and the Heritage Village nearby.")),
    dict(slug="istanbul", name="Istanbul", country="Türkiye", country_slug="turkiye", city="Istanbul", region="international", region_label="Türkiye", category="culture", short="Historic quarters, busy bazaars and views across the Bosphorus.", description="Istanbul spans Europe and Asia on either side of the Bosphorus. Explore the landmarks of the Historic Peninsula, the streets of Beyoğlu, the markets and the neighbourhoods of the Asian Side.", url="https://goturkiye.com/istanbul", publisher="GoTürkiye", highlight=("Historic Peninsula and Bosphorus", "The city's oldest landmarks, beside the strait that divides two continents.")),
    dict(slug="cappadocia", name="Cappadocia", country="Türkiye", country_slug="turkiye", city="Nevşehir region", region="international", region_label="Central Anatolia", category="nature", short="Fairy chimneys, rock-cut dwellings and underground cities.", description="Cappadocia is a region of Central Anatolia shaped by fairy chimneys and unusual rock formations. Rock-carved settlements and underground cities are part of its history.", url="https://goturkiye.com/cappadocia", publisher="GoTürkiye", highlight=("Fairy chimneys and underground cities", "Natural rock towers above ground, and carved settlements below it.")),
    dict(slug="kuala-lumpur", name="Kuala Lumpur", country="Malaysia", country_slug="malaysia", city="Kuala Lumpur", region="international", region_label="Malaysia", category="city", short="The Petronas Twin Towers, heritage quarters and busy markets.", description="Kuala Lumpur is Malaysia's capital, where modern towers stand close to heritage quarters, markets and lively neighbourhoods. The Petronas Twin Towers and Central Market are among its best-known sights.", url="https://ebrochures.malaysia.travel/en/malaysia-travel-guide/kuala-lumpur/", publisher="Tourism Malaysia", highlight=("Petronas Twin Towers and heritage quarters", "The city's famous twin towers, with Central Market and older neighbourhoods to explore.")),
    dict(slug="langkawi", name="Langkawi", country="Malaysia", country_slug="malaysia", city="Langkawi", region="international", region_label="Malaysia", category="coastal", short="Island beaches, sea caves and dramatic limestone landscapes.", description="Langkawi is a group of islands off the northwest coast of Peninsular Malaysia. Beaches, nature areas and geological landscapes of karsts, caves and sea arches make it a favourite for relaxed holidays.", url="https://ebrochures.malaysia.travel/en/langkawi/langkawi-welcome/", publisher="Tourism Malaysia", highlight=("Island and geopark landscapes", "Limestone karsts, caves and sea arches across the islands.")),
    dict(slug="bangkok", name="Bangkok", country="Thailand", country_slug="thailand", city="Bangkok", region="international", region_label="Thailand", category="city", short="Riverside temples, museums and colourful city markets.", description="Bangkok is Thailand's capital, known for temples such as Wat Pho and Wat Arun. Museums, parks, markets and shopping districts fill out a city stay.", url="https://www.tourismthailand.org/Destinations/Provinces/bangkok/219", publisher="Tourism Authority of Thailand", highlight=("Wat Pho and Wat Arun", "Two of the city's most famous temples, on opposite sides of the river.")),
    dict(slug="phuket", name="Phuket", country="Thailand", country_slug="thailand", city="Phuket", region="international", region_label="Thailand", category="coastal", short="Andaman Sea beaches and the historic streets of Old Town.", description="Phuket is an island province in southern Thailand on the Andaman Sea. Beaches, shrines and the historic streets of Phuket Old Town are its main draws.", url="https://www.tourismthailand.org/Destinations/Provinces/phuket/350", publisher="Tourism Authority of Thailand", highlight=("Phuket Old Town and coastal areas", "Historic streets in town, and beaches along the coast.")),
    dict(slug="baku", name="Baku", country="Azerbaijan", country_slug="azerbaijan", city="Baku", region="international", region_label="Azerbaijan", category="culture", short="A walled Old City set against a modern Caspian skyline.", description="Baku is the capital of Azerbaijan, on the shore of the Caspian Sea. Its walled Old City, Icherisheher, sits beside a modern skyline.", url="https://azerbaijan.travel/explore-bakus-old-city", publisher="Azerbaijan Tourism Board", highlight=("Icherisheher (Old City)", "The walled historic district at the heart of Baku.")),
    dict(slug="tashkent", name="Tashkent", country="Uzbekistan", country_slug="uzbekistan", city="Tashkent", region="international", region_label="Uzbekistan", category="culture", short="City squares, traditional bazaars and the Hazrati Imam complex.", description="Tashkent is the capital of Uzbekistan. Visitors explore its cultural sites, museums, public squares and traditional markets.", url="https://uzbekistan.travel/en/i/tashkent/", publisher="Uzbekistan Tourism", highlight=("Hazrati Imam and city bazaars", "A historic religious complex, along with the city's traditional markets.")),
    dict(slug="makkah", name="Makkah", country="Saudi Arabia", country_slug="saudi-arabia", city="Makkah", region="international", region_label="Saudi Arabia", category="pilgrimage", short="Islam's holiest city and the heart of every Umrah journey.", description="Makkah, in Saudi Arabia, is the holiest city in Islam and home to Masjid al-Haram and the Kaaba. Our team can help you plan an Umrah around your dates and hotel preferences.", url="https://www.discovermakkah.sa/en/plan-your-trip/discover-your-destination/interactive-map", publisher="Discover Makkah", highlight=("Masjid al-Haram", "The Grand Mosque of Makkah, which surrounds the Kaaba.")),
    dict(slug="madinah", name="Madinah", country="Saudi Arabia", country_slug="saudi-arabia", city="Madinah", region="international", region_label="Saudi Arabia", category="pilgrimage", short="Home to Al-Masjid an-Nabawi, the Prophet's Mosque.", description="Madinah, in Saudi Arabia, is the second holiest city in Islam and home to Al-Masjid an-Nabawi, the Prophet's Mosque. Many pilgrims visit it as part of their Umrah journey.", url="https://www.visitsaudi.com/en/destinations/madinah", publisher="Visit Saudi", highlight=("Al-Masjid an-Nabawi", "The Prophet's Mosque, at the centre of Madinah.")),
]


class Command(BaseCommand):
    help = "Create the Phase 13C destination inspiration catalogue without overwriting existing content."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Report planned additions without writing records.")

    @transaction.atomic
    def handle(self, *args, **options):
        if options["dry_run"]:
            self.stdout.write(f"Would ensure {len(COUNTRIES)} countries and {len(DESTINATIONS)} destination pages.")
            self.stdout.write("No packages, prices, departures, flags or image records would be created.")
            return

        country_map = {}
        countries_created = 0
        for slug, name, iso_code, region_label, source_url, publisher in COUNTRIES:
            country, created = Country.objects.get_or_create(
                slug=slug,
                defaults={"name": name, "iso_code": iso_code, "region_label": region_label, "is_active": True},
            )
            countries_created += int(created)
            country_map[slug] = country
            if not CountryContentSource.objects.filter(country=country, source_url=source_url).exists():
                CountryContentSource.objects.create(
                    country=country,
                    title=f"Official tourism information: {name}",
                    publisher=publisher,
                    source_url=source_url,
                    reviewed_on=REVIEWED_ON,
                    notes="Reference for country-level destination catalogue context; no visa or safety advice is inferred.",
                )

        destinations_created = 0
        categories_set = 0
        sources_created = 0
        highlights_created = 0
        for item in DESTINATIONS:
            country = country_map[item["country_slug"]]
            defaults = {
                "name": item["name"],
                "country": item["country"],
                "country_record": country,
                "city": item["city"],
                "region": item["region"],
                "region_label": item["region_label"],
                "category": item["category"],
                "short_description": item["short"],
                "description": item["description"],
                "is_featured": item["slug"] in {"hunza", "skardu"},
                "is_active": True,
            }
            destination, created = Destination.objects.get_or_create(slug=item["slug"], defaults=defaults)
            destinations_created += int(created)

            # The existing Dubai row is preserved. Only the newly approved
            # category value and a missing country relation may be filled.
            if not created and destination.slug == "dubai":
                update_fields = []
                if not destination.category:
                    destination.category = item["category"]
                    update_fields.append("category")
                    categories_set += 1
                if destination.country_record_id is None:
                    destination.country_record = country
                    update_fields.append("country_record")
                if update_fields:
                    destination.save(update_fields=update_fields)

            if not DestinationContentSource.objects.filter(destination=destination, source_url=item["url"]).exists():
                DestinationContentSource.objects.create(
                    destination=destination,
                    title=f"Official destination information: {item['name']}",
                    publisher=item["publisher"],
                    source_url=item["url"],
                    reviewed_on=REVIEWED_ON,
                    notes="Used to review the concise destination description and highlight shown on this page.",
                )
                sources_created += 1

            title, description = item["highlight"]
            if not DestinationHighlight.objects.filter(destination=destination, source_url=item["url"]).exists():
                DestinationHighlight.objects.create(
                    destination=destination,
                    title=title,
                    description=description,
                    sort_order=1,
                    source_url=item["url"],
                    source_name=item["publisher"],
                    reviewed_on=REVIEWED_ON,
                )
                highlights_created += 1

        self.stdout.write(self.style.SUCCESS(
            f"Countries created: {countries_created}; destination pages created: {destinations_created}; "
            f"existing Dubai category values filled: {categories_set}; source records created: {sources_created}; "
            f"highlights created: {highlights_created}."
        ))
        self.stdout.write("No package, price, availability, departure, flag or photo records were fabricated.")
