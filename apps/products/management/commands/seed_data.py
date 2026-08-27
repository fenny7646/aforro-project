import random
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.db import transaction
from faker import Faker

from apps.products.models import Category, Product
from apps.stores.models import Store, Inventory


class Command(BaseCommand):
    help = "Seeds database with dummy categories, products, stores, and inventory"

    def add_arguments(self, parser):
        parser.add_argument(
            '--categories',
            type=int,
            default=15,
            help='Number of categories to generate (minimum 10)'
        )
        parser.add_argument(
            '--products',
            type=int,
            default=1200,
            help='Number of products to generate (minimum 1000)'
        )
        parser.add_argument(
            '--stores',
            type=int,
            default=25,
            help='Number of stores to generate (minimum 20)'
        )
        parser.add_argument(
            '--min-store-inventory',
            type=int,
            default=350,
            help='Minimum products per store inventory (minimum 300)'
        )

    def handle(self, *args, **options):
        fake = Faker()
        num_categories = max(options['categories'], 10)
        num_products = max(options['products'], 1000)
        num_stores = max(options['stores'], 20)
        min_store_inventory = max(options['min_store_inventory'], 300)

        self.stdout.write(self.style.NOTICE("Starting database seeding..."))

        with transaction.atomic():
            # 1. Generate Categories
            self.stdout.write(f"Generating {num_categories} categories...")
            category_names = [
                "Groceries", "Beverages", "Snacks & Confectionery", "Fresh Produce",
                "Dairy & Eggs", "Bakery & Bread", "Meat & Seafood", "Personal Care",
                "Household Supplies", "Baby Care", "Pet Supplies", "Health & Wellness",
                "Frozen Foods", "Organic & Gourmet", "Pantry Staples", "Kitchen Essentials"
            ]
            # Ensure unique category names up to num_categories
            while len(category_names) < num_categories:
                category_names.append(f"{fake.unique.word().capitalize()} Essentials")

            categories = []
            for name in category_names[:num_categories]:
                cat, _ = Category.objects.get_or_create(name=name)
                categories.append(cat)

            # 2. Generate Products
            self.stdout.write(f"Generating {num_products} products...")
            existing_product_count = Product.objects.count()
            needed_products = max(0, num_products - existing_product_count)

            if needed_products > 0:
                products_to_create = []
                for _ in range(needed_products):
                    title = f"{fake.word().capitalize()} {fake.word().capitalize()} {fake.word().capitalize()}"
                    desc = fake.sentence(nb_words=12) if random.random() > 0.15 else ""
                    price = Decimal(f"{random.uniform(1.99, 499.99):.2f}")
                    cat = random.choice(categories)
                    products_to_create.append(
                        Product(
                            title=title,
                            description=desc,
                            price=price,
                            category=cat
                        )
                    )

                Product.objects.bulk_create(products_to_create, batch_size=1000)

            all_products = list(Product.objects.all())
            self.stdout.write(f"Total available products: {len(all_products)}")

            # 3. Generate Stores
            self.stdout.write(f"Generating {num_stores} stores...")
            existing_store_count = Store.objects.count()
            needed_stores = max(0, num_stores - existing_store_count)

            if needed_stores > 0:
                stores_to_create = []
                for _ in range(needed_stores):
                    store_name = f"{fake.company()} - {fake.city()} Branch"
                    location = f"{fake.street_address()}, {fake.city()}, {fake.state()}"
                    stores_to_create.append(
                        Store(name=store_name, location=location)
                    )
                Store.objects.bulk_create(stores_to_create, batch_size=100)

            all_stores = list(Store.objects.all())
            self.stdout.write(f"Total available stores: {len(all_stores)}")

            # 4. Generate Inventory for each store
            self.stdout.write("Generating inventory for each store...")
            inventory_items_to_create = []

            for store in all_stores:
                # Pick a random sample of products for this store (at least min_store_inventory)
                target_count = min(len(all_products), random.randint(min_store_inventory, max(min_store_inventory + 50, len(all_products))))
                selected_products = random.sample(all_products, target_count)

                # Get existing product IDs in this store to avoid unique constraint violations
                existing_product_ids = set(
                    Inventory.objects.filter(store=store).values_list('product_id', flat=True)
                )

                for prod in selected_products:
                    if prod.id not in existing_product_ids:
                        qty = random.randint(5, 500)
                        inventory_items_to_create.append(
                            Inventory(
                                store=store,
                                product=prod,
                                quantity=qty
                            )
                        )

            if inventory_items_to_create:
                Inventory.objects.bulk_create(
                    inventory_items_to_create,
                    batch_size=2000,
                    ignore_conflicts=True
                )

        self.stdout.write(self.style.SUCCESS("Database successfully seeded!"))
