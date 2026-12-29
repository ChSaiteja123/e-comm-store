from django.core.management.base import BaseCommand, CommandError
from django.utils.text import slugify

from store.models import Category, Product, ProductVariant


PRODUCTS = [
    {
        "category": "groceries-pulses",
        "name": "Organic Sona Masuri Rice",
        "telugu": "సోనా మసూరి బియ్యం",
        "price": "68.00",
        "unit": "kg",
        "badge": "Farm fresh",
        "image": "photo-1586201375761-83865001e31c",
    },
    {
        "category": "groceries-pulses",
        "name": "Toor Dal",
        "telugu": "కందిపప్పు",
        "price": "145.00",
        "unit": "kg",
        "badge": "Protein rich",
        "image": "photo-1612869538502-b5baa439abd7",
    },
    {
        "category": "groceries-pulses",
        "name": "Red Chilli Powder",
        "telugu": "కారం పొడి",
        "price": "95.00",
        "unit": "250g",
        "badge": "Sun dried",
        "image": "photo-1596040033229-a9821ebd058d",
    },
    {
        "category": "groceries-pulses",
        "name": "Turmeric Powder",
        "telugu": "పసుపు పొడి",
        "price": "85.00",
        "unit": "250g",
        "badge": "Pure turmeric",
        "image": "photo-1702041295331-840d4d9aa7c9",
    },
    {
        "category": "groceries-pulses",
        "name": "Natural Jaggery",
        "telugu": "బెల్లం",
        "price": "78.00",
        "unit": "500g",
        "badge": "No chemicals",
        "image": "/static/images/natural-jaggery.webp",
    },
    {
        "category": "personal-care",
        "name": "Natural Herbal Soaps",
        "telugu": "సహజ మూలికల సబ్బులు",
        "price": "55.00",
        "unit": "100g",
        "badge": "Handmade",
        "image": "photo-1584305574647-0cc949a2bb9f",
    },
    {
        "category": "personal-care",
        "name": "Neem & Aloe Shampoo",
        "telugu": "వేప & కలబంద షాంపూ",
        "price": "120.00",
        "unit": "200ml",
        "badge": "Plant powered",
        "image": "photo-1608248543803-ba4f8c70ae0b",
    },
    {
        "category": "personal-care",
        "name": "Bhringraj Hair Oil",
        "telugu": "భృంగరాజ్ జుట్టు నూనె",
        "price": "165.00",
        "unit": "200ml",
        "badge": "Traditional care",
        "image": "photo-1602143407151-7111542de6e8",
    },
    {
        "category": "personal-care",
        "name": "Sandalwood Face Cream",
        "telugu": "చందనం ఫేస్ క్రీమ్",
        "price": "185.00",
        "unit": "50g",
        "badge": "Gentle care",
        "image": "photo-1556229010-6c3f2c9ca5f8",
    },
    {
        "category": "dry-fruits",
        "name": "Mixed Dry Fruits",
        "telugu": "మిక్స్‌డ్ డ్రై ఫ్రూట్స్",
        "price": "260.00",
        "unit": "250g",
        "badge": "Energy packed",
        "image": "/static/images/dry-fruits-nuts.webp",
    },
    {
        "category": "dry-fruits",
        "name": "California Almonds",
        "telugu": "కాలిఫోర్నియా బాదం",
        "price": "340.00",
        "unit": "250g",
        "badge": "Premium pick",
        "image": "photo-1602948750761-97ea79ee42ec",
    },
    {
        "category": "dry-fruits",
        "name": "Roasted Cashews",
        "telugu": "వేయించిన జీడిపప్పు",
        "price": "390.00",
        "unit": "250g",
        "badge": "Small batch",
        "image": "photo-1726771517475-e7acdd34cd8a",
    },
    {
        "category": "dry-fruits",
        "name": "Medjool Dates",
        "telugu": "మెడ్‌జూల్ ఖర్జూరం",
        "price": "220.00",
        "unit": "250g",
        "badge": "Naturally sweet",
        "image": "photo-1710228010206-934856204165",
    },
    {
        "category": "dry-fruits",
        "name": "Golden Raisins",
        "telugu": "ఎండు ద్రాక్ష",
        "price": "145.00",
        "unit": "250g",
        "badge": "Naturally dried",
        "image": "photo-1596591606975-97ee5cef3a1e",
    },
    {
        "category": "oils-ghee",
        "name": "Cold-Pressed Groundnut Oil",
        "telugu": "చెక్క గానుగ వేరుశెనగ నూనె",
        "price": "280.00",
        "unit": "1L",
        "badge": "Wood pressed",
        "image": "photo-1474979266404-7eaacbcd87c5",
    },
    {
        "category": "oils-ghee",
        "name": "Pure Homemade Cow Ghee",
        "telugu": "స్వచ్ఛమైన ఆవు నెయ్యి",
        "price": "420.00",
        "unit": "500ml",
        "badge": "Homemade",
        "image": "photo-1589985270826-4b7bb135bc9d",
    },
    {
        "category": "oils-ghee",
        "name": "Sesame Gingelly Oil",
        "telugu": "నువ్వుల నూనె",
        "price": "310.00",
        "unit": "1L",
        "badge": "Cold pressed",
        "image": "photo-1547592180-85f173990554",
    },
    {
        "category": "oils-ghee",
        "name": "Cold-Pressed Coconut Oil",
        "telugu": "కొబ్బరి నూనె",
        "price": "250.00",
        "unit": "1L",
        "badge": "Pure & natural",
        "image": "photo-1608571423902-eed4a5ad8108",
    },
    {
        "category": "snacks-traditional",
        "name": "Murukku Janthikalu",
        "telugu": "మురుకులు / జంతికలు",
        "price": "120.00",
        "unit": "250g",
        "badge": "Made today",
        "image": "photo-1621939514649-280e2aa136e8",
    },
    {
        "category": "snacks-traditional",
        "name": "Boondi Laddu",
        "telugu": "బూంది లడ్డు",
        "price": "160.00",
        "unit": "4 pcs",
        "badge": "Festive favourite",
        "image": "photo-1605197161470-5d1a353c8f11",
    },
    {
        "category": "snacks-traditional",
        "name": "Peanut Chikki",
        "telugu": "పల్లీ చిక్కీ",
        "price": "90.00",
        "unit": "200g",
        "badge": "Jaggery sweetened",
        "image": "photo-1590080877777-6d3fc9a2d0b1",
    },
    {
        "category": "snacks-traditional",
        "name": "Filter Coffee Powder",
        "telugu": "ఫిల్టర్ కాఫీ పొడి",
        "price": "175.00",
        "unit": "250g",
        "badge": "Freshly ground",
        "image": "photo-1442512595331-e89e73853f31",
    },
]

CATEGORIES = [
    {
        "slug": "groceries-pulses",
        "name": "Groceries & Pulses",
        "telugu": "సరుకులు & పప్పుధాన్యాలు",
        "description": "Everyday grains, pulses and pantry favourites.",
        "image": "photo-1542838132-92c53300491e",
        "order": 1,
    },
    {
        "slug": "personal-care",
        "name": "Cosmetics & Personal Care",
        "telugu": "కాస్మెటిక్స్ & సంప్రదాయ సంరక్షణ",
        "description": "Gentle, nature-inspired everyday care.",
        "image": "photo-1598440947619-2c35fc9aa908",
        "order": 2,
    },
    {
        "slug": "dry-fruits",
        "name": "Dry Fruits & Nuts",
        "telugu": "ఎండిన పండ్లు / నట్స్",
        "description": "Wholesome nuts and naturally sweet treats.",
        "image": "/static/images/dry-fruits-nuts.webp",
        "order": 3,
    },
    {
        "slug": "oils-ghee",
        "name": "Edible Oils & Ghee",
        "telugu": "వంట నూనెలు & నెయ్యి",
        "description": "Traditional oils and homemade goodness.",
        "image": "photo-1607623814075-e51df1bdc82f",
        "order": 4,
    },
    {
        "slug": "snacks-traditional",
        "name": "Snacks & Traditional Foods",
        "telugu": "పిండివంటలు & సాంప్రదాయ తినుబండారాలు",
        "description": "Village snacks and timeless flavours.",
        "image": "photo-1576618148400-f54bed99fcfd",
        "order": 5,
    },
]


def image_url(photo_id):
    if photo_id.startswith("/static/"):
        return photo_id
    return f"https://images.unsplash.com/{photo_id}?auto=format&fit=crop&w=1000&q=85"


class Command(BaseCommand):
    help = "Create or update the village store categories, products and variants."

    def handle(self, *args, **options):
        product_image_ids = [item["image"] for item in PRODUCTS]
        category_image_ids = [item["image"] for item in CATEGORIES]
        if len(product_image_ids) != len(set(product_image_ids)):
            raise CommandError("Each seeded product must have a unique image mapping.")
        if len(category_image_ids) != len(set(category_image_ids)):
            raise CommandError("Each seeded category must have a unique image mapping.")

        categories = {}
        for item in CATEGORIES:
            category, _ = Category.objects.update_or_create(
                slug=item["slug"],
                defaults={
                    "name": item["name"],
                    "telugu_name": item["telugu"],
                    "description": item["description"],
                    "image_url": image_url(item["image"]),
                    "sort_order": item["order"],
                },
            )
            categories[item["slug"]] = category

        for index, item in enumerate(PRODUCTS):
            product_slug = slugify(item["name"])
            product, _ = Product.objects.update_or_create(
                slug=product_slug,
                defaults={
                    "category": categories[item["category"]],
                    "name": item["name"],
                    "telugu_name": item["telugu"],
                    "description": (
                        f"{item['name']} selected with care for your family. "
                        "A fresh, dependable everyday favourite from Mana Ouri Sarukulu."
                    ),
                    "image_url": image_url(item["image"]),
                    "badge": item["badge"],
                    "is_featured": index < 8,
                    "is_active": True,
                },
            )
            base_price = int(float(item["price"]))
            unit = item["unit"]
            variants = [
                (unit, item["price"], 40),
                (
                    self._larger_variant(unit),
                    f"{base_price * self._larger_price_factor(unit):.2f}",
                    25,
                ),
            ]
            for name, price, stock in variants:
                ProductVariant.objects.update_or_create(
                    product=product,
                    name=name,
                    defaults={"price": price, "stock": stock, "is_active": True},
                )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {Category.objects.count()} categories, "
                f"{Product.objects.count()} products and {ProductVariant.objects.count()} variants."
            )
        )

    @staticmethod
    def _larger_variant(unit):
        larger_units = {
            "kg": "5kg",
            "250g": "500g",
            "500g": "1kg",
            "100g": "3 x 100g",
            "200ml": "500ml",
            "50g": "100g",
            "1L": "5L",
            "500ml": "1L",
            "4 pcs": "8 pcs",
            "200g": "400g",
        }
        return larger_units.get(unit, f"2 x {unit}")

    @staticmethod
    def _larger_price_factor(unit):
        factors = {
            "kg": 4.5,
            "250g": 1.9,
            "500g": 1.9,
            "100g": 2.85,
            "200ml": 2.4,
            "50g": 1.9,
            "1L": 4.5,
            "500ml": 1.9,
            "4 pcs": 1.9,
            "200g": 1.9,
        }
        return factors.get(unit, 1.9)
