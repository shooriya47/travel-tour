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

# Each record uses a tourism authority or government source URL. The copy is
# concise and source-linked; it does not claim a tour, supplier or availability.
DESTINATIONS = [
    dict(slug="hunza", name="Hunza", country="Pakistan", country_slug="pakistan", city="Hunza", region="pakistan", region_label="Gilgit-Baltistan", category="mountains", short="A mountain valley in Gilgit-Baltistan with cultural heritage sites and high Karakoram scenery.", description="Hunza is a district and valley in Gilgit-Baltistan. The regional tourism department highlights Altit and Baltit forts, Attabad Lake, Passu and Gulmit among the area's cultural and landscape attractions.", url="https://visitgilgitbaltistan.gov.pk/public/district/id/8", publisher="Government of Gilgit-Baltistan Tourism Department", highlight=("Altit and Baltit forts", "The regional tourism department lists both restored forts among Hunza's heritage attractions.")),
    dict(slug="skardu", name="Skardu", country="Pakistan", country_slug="pakistan", city="Skardu", region="pakistan", region_label="Gilgit-Baltistan", category="mountains", short="A Gilgit-Baltistan destination associated with mountain landscapes, lakes and cultural sites.", description="Skardu is a district in Baltistan, Gilgit-Baltistan. The official regional tourism listing names Kharpocho Fort, Manthal Rock, Sadpara and Kachura lakes, and the Katpana cold desert among its visitor locations.", url="https://www.visitgilgitbaltistan.gov.pk/public/index.php/district/id/3", publisher="Government of Gilgit-Baltistan Tourism Department", highlight=("Kharpocho Fort and Manthal Rock", "Both are named among Skardu's tourist spots by the regional tourism department.")),
    dict(slug="fairy-meadows", name="Fairy Meadows", country="Pakistan", country_slug="pakistan", city="Diamer District", region="pakistan", region_label="Gilgit-Baltistan", category="adventure", short="An alpine meadow in Diamer District, known for views towards Nanga Parbat.", description="Fairy Meadows, locally known as Joot, is a meadow in Diamer District at the base of Nanga Parbat's north face. The Gilgit-Baltistan tourism department describes it as a scenic area associated with the Raikot valley and nearby mountain views.", url="https://e-tourism.visitgilgitbaltistan.gov.pk/tourist-destinations/fairymeadows", publisher="Tourism Department, Gilgit-Baltistan", highlight=("Nanga Parbat setting", "The official regional destination page places Fairy Meadows beneath the north face of Nanga Parbat.")),
    dict(slug="naran-kaghan", name="Naran & Kaghan", country="Pakistan", country_slug="pakistan", city="Kaghan Valley", region="pakistan", region_label="Khyber Pakhtunkhwa", category="nature", short="A valley and town pairing in Khyber Pakhtunkhwa, with Lake Saif ul Malook noted in official tourism material.", description="Kaghan Valley is in Khyber Pakhtunkhwa, and Naran is a town in its upper valley. Pakistan's tourism booklet identifies Lake Saif ul Malook among the day-excursion locations associated with Naran.", url="https://tourism.gov.pk/publications/Kaghan%20Booklet.pdf", publisher="Pakistan Tourism Development Corporation / Tourism Corporation Khyber Pakhtunkhwa", highlight=("Lake Saif ul Malook", "The Kaghan Valley travel guide identifies the lake as a notable excursion from Naran.")),
    dict(slug="swat", name="Swat", country="Pakistan", country_slug="pakistan", city="Swat Valley", region="pakistan", region_label="Khyber Pakhtunkhwa", category="nature", short="A valley in Khyber Pakhtunkhwa with a landscape and cultural heritage documented by official sources.", description="Swat Valley follows the upper Swat River in Khyber Pakhtunkhwa. Pakistan's official tourism guide refers to the valley and Mahodand Lake; this page offers destination inspiration and does not provide current travel or security advice.", url="https://tourism.gov.pk/publications/northern_pak_guidemap.pdf", publisher="Pakistan Tourism Development Corporation", highlight=("Ushu, Malam Jabba and Mahodand Lake", "The official northern Pakistan guide names these Swat-area places.")),
    dict(slug="neelum-valley", name="Neelum Valley", country="Pakistan", country_slug="pakistan", city="Neelum Valley", region="pakistan", region_label="Azad Jammu and Kashmir", category="nature", short="A forested valley in Azad Jammu and Kashmir, described by the AJK government tourism page.", description="The AJK tourism department describes Neelum Valley north and northeast of Muzaffarabad, following the Neelum River and including named settlements and wooded mountain scenery. This is destination information, not route or conditions advice.", url="https://ajkcs.gov.pk/Tour_NeeVal.aspx", publisher="Government of Azad Jammu and Kashmir", highlight=("Neelum River valley", "The AJK government destination page describes the valley's river, wooded hills and settlements.")),
    dict(slug="murree-galiyat", name="Murree & Galiyat", country="Pakistan", country_slug="pakistan", city="Murree and Galiyat", region="pakistan", region_label="Punjab and Khyber Pakhtunkhwa", category="nature", short="A collection of hill destinations across the Murree and Galiyat area.", description="Murree and the adjoining Galiyat hill region are presented in official tourism material as mountain and hill destinations near Islamabad. The Punjab tourism department lists Murree and Patriata among places in the district.", url="https://tourism.punjab.gov.pk/murree-and-gallies", publisher="Tourism, Archaeology and Museums Department, Government of Punjab", highlight=("Murree and Patriata", "The Punjab tourism department describes Murree and Patriata as hill destinations in the district.")),
    dict(slug="lahore", name="Lahore", country="Pakistan", country_slug="pakistan", city="Lahore", region="pakistan", region_label="Punjab", category="culture", short="Punjab's major city, with historic places and a living cultural scene.", description="Lahore's Walled City is a focus of the Government of Punjab's conservation and visitor information. Explore the city's historic quarters and cultural places through official resources; no itinerary or access arrangement is implied.", url="https://walledcitylahore.gop.pk/", publisher="Walled City of Lahore Authority", highlight=("Walled City of Lahore", "The Walled City Authority provides official information about the historic urban area and its heritage.")),
    dict(slug="dubai", name="Dubai", country="United Arab Emirates", country_slug="united-arab-emirates", city="Dubai", region="international", region_label="United Arab Emirates", category="city", short="", description="", url="https://www.visitdubai.com/en/travel-trade/explore-dubai/about-dubai", publisher="Visit Dubai", highlight=("Dubai destination information", "Visit Dubai maintains official destination information for the emirate.")),
    dict(slug="abu-dhabi", name="Abu Dhabi", country="United Arab Emirates", country_slug="united-arab-emirates", city="Abu Dhabi", region="international", region_label="United Arab Emirates", category="culture", short="The UAE capital, with waterfront areas and cultural landmarks described by official tourism sources.", description="Experience Abu Dhabi's official tourism site presents the Corniche as a waterfront area and points to nearby cultural and heritage places including Qasr Al Hosn, Qasr Al Watan and Heritage Village.", url="https://visitabudhabi.ae/en/where-to-go/marinas-waterfronts/corniche", publisher="Experience Abu Dhabi", highlight=("Corniche and nearby landmarks", "The official destination site connects the Corniche area with Qasr Al Hosn, Qasr Al Watan and Heritage Village.")),
    dict(slug="istanbul", name="Istanbul", country="Türkiye", country_slug="turkiye", city="Istanbul", region="international", region_label="Türkiye", category="culture", short="A transcontinental city with historic areas, markets and the Bosphorus.", description="GoTürkiye describes Istanbul as a city with historic landmarks, the Bosphorus, marketplaces and districts including the Historic Peninsula, Beyoğlu and the Asian Side.", url="https://goturkiye.com/istanbul", publisher="GoTürkiye", highlight=("Historic Peninsula and Bosphorus", "GoTürkiye lists the Historic Peninsula and Bosphorus among Istanbul's destination areas.")),
    dict(slug="cappadocia", name="Cappadocia", country="Türkiye", country_slug="turkiye", city="Nevşehir region", region="international", region_label="Central Anatolia", category="nature", short="A Central Anatolian region known for distinctive rock formations and underground cities.", description="GoTürkiye describes Cappadocia as a landscape shaped by fairy chimneys and geological formations, with rock-carved settlements and underground cities forming part of its natural and cultural heritage.", url="https://goturkiye.com/cappadocia", publisher="GoTürkiye", highlight=("Fairy chimneys and underground cities", "GoTürkiye identifies these geological and historic features as characteristic of Cappadocia.")),
    dict(slug="kuala-lumpur", name="Kuala Lumpur", country="Malaysia", country_slug="malaysia", city="Kuala Lumpur", region="international", region_label="Malaysia", category="city", short="Malaysia's capital, with prominent city landmarks, heritage quarters and cultural districts.", description="Tourism Malaysia's city guide describes Kuala Lumpur as Malaysia's capital and highlights the contrast of modern landmarks, heritage quarters, markets and neighbourhoods.", url="https://ebrochures.malaysia.travel/en/malaysia-travel-guide/kuala-lumpur/", publisher="Tourism Malaysia", highlight=("Petronas Twin Towers and heritage quarters", "Tourism Malaysia lists the Petronas Twin Towers, Central Market and historic neighbourhoods in its Kuala Lumpur guide.")),
    dict(slug="langkawi", name="Langkawi", country="Malaysia", country_slug="malaysia", city="Langkawi", region="international", region_label="Malaysia", category="coastal", short="An island group off the northwest coast of Peninsular Malaysia, with coastal and geological landscapes.", description="Tourism Malaysia describes Langkawi as a group of islands off the northwestern coast of Peninsular Malaysia and notes its geological landscapes, beaches and nature areas.", url="https://ebrochures.malaysia.travel/en/langkawi/langkawi-welcome/", publisher="Tourism Malaysia", highlight=("Island and geopark landscapes", "Tourism Malaysia describes Langkawi's islands and geological heritage, including karsts, caves and sea arches.")),
    dict(slug="bangkok", name="Bangkok", country="Thailand", country_slug="thailand", city="Bangkok", region="international", region_label="Thailand", category="city", short="Thailand's capital, with historic temples, museums, markets and city districts.", description="The Tourism Authority of Thailand lists Bangkok landmarks including Wat Pho and Wat Arun, alongside museums, parks, markets and shopping areas.", url="https://www.tourismthailand.org/Destinations/Provinces/bangkok/219", publisher="Tourism Authority of Thailand", highlight=("Wat Pho and Wat Arun", "The Tourism Authority of Thailand lists both temples among Bangkok's notable places.")),
    dict(slug="phuket", name="Phuket", country="Thailand", country_slug="thailand", city="Phuket", region="international", region_label="Thailand", category="coastal", short="An island province in southern Thailand on the Andaman Sea, with beaches and historic town areas.", description="The Tourism Authority of Thailand describes Phuket as an island province on the Andaman Sea and lists beaches, shrines and Phuket Old Town among its points of interest.", url="https://www.tourismthailand.org/Destinations/Provinces/phuket/350", publisher="Tourism Authority of Thailand", highlight=("Phuket Old Town and coastal areas", "The Tourism Authority of Thailand includes Phuket Old Town and the island's beaches in its destination overview.")),
    dict(slug="baku", name="Baku", country="Azerbaijan", country_slug="azerbaijan", city="Baku", region="international", region_label="Azerbaijan", category="culture", short="Azerbaijan's capital, where the historic Old City sits within a modern urban setting.", description="The Azerbaijan Tourism Board presents Baku's Old City, Icherisheher, as a historic district and a major part of the capital's cultural landscape.", url="https://azerbaijan.travel/explore-bakus-old-city", publisher="Azerbaijan Tourism Board", highlight=("Icherisheher (Old City)", "The Azerbaijan Tourism Board's Baku guide focuses on the walled historic district.")),
    dict(slug="tashkent", name="Tashkent", country="Uzbekistan", country_slug="uzbekistan", city="Tashkent", region="international", region_label="Uzbekistan", category="culture", short="Uzbekistan's capital, with cultural places and public spaces featured by the national tourism portal.", description="Uzbekistan's tourism portal presents Tashkent through its cultural sites, markets, museums and public spaces. This page offers destination inspiration and no travel or entry advice.", url="https://uzbekistan.travel/en/i/tashkent/", publisher="Uzbekistan Tourism", highlight=("Hazrati Imam and city bazaars", "The Uzbekistan tourism portal includes the Hazrati Imam complex and traditional bazaars in its Tashkent overview.")),
    dict(slug="makkah", name="Makkah", country="Saudi Arabia", country_slug="saudi-arabia", city="Makkah", region="international", region_label="Saudi Arabia", category="pilgrimage", short="A sacred city and pilgrimage destination with official destination information available through Discover Makkah.", description="Makkah is a sacred city in Saudi Arabia. The official Discover Makkah portal provides destination information and an interactive map; service arrangements, dates and availability require a separate enquiry.", url="https://www.discovermakkah.sa/en/plan-your-trip/discover-your-destination/interactive-map", publisher="Discover Makkah", highlight=("Official destination information", "Discover Makkah provides a destination portal and interactive map for the city.")),
    dict(slug="madinah", name="Madinah", country="Saudi Arabia", country_slug="saudi-arabia", city="Madinah", region="international", region_label="Saudi Arabia", category="pilgrimage", short="A sacred city in Saudi Arabia, with destination information published by Visit Saudi.", description="Madinah is a sacred city in Saudi Arabia. Visit Saudi provides an official destination overview; this page does not represent a scheduled departure, hotel arrangement or confirmed package.", url="https://www.visitsaudi.com/en/destinations/madinah", publisher="Visit Saudi", highlight=("Madinah destination overview", "Visit Saudi publishes an official destination overview for Madinah.")),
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
            if not DestinationHighlight.objects.filter(destination=destination, title=title).exists():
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
