import os
import django
import random

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gf.settings')
django.setup()

from customer.models import Category, Product, SubProduct, Item
from django.utils.text import slugify

def populate():
    print("Creating Categories...")
    icons = ['🎂', '💍', '🎁', '🎈', '🍫', '🌹', '🧸', '🎉', '👗', '👕']
    categories_to_create = []
    for i in range(1, 21):
        name = f"Category {random.randint(1000, 9999)} - {i}"
        categories_to_create.append(
            Category(
                name=name,
                slug=slugify(name) + f"-{i}",
                icon=random.choice(icons)
            )
        )
    Category.objects.bulk_create(categories_to_create)
    print(f"Created {len(categories_to_create)} categories.")

    # Refresh categories list
    categories = list(Category.objects.all())
    
    print("Creating Items...")
    items_to_create = []
    for i in range(1, 501):
        name = f"Item {random.randint(10000, 99999)} - {i}"
        items_to_create.append(
            Item(
                category=random.choice(categories),
                name=name,
                slug=slugify(name) + f"-{i}",
                description=f"Description for {name}",
                cost_price=round(random.uniform(5.0, 100.0), 2),
                stock=random.randint(0, 500)
            )
        )
    Item.objects.bulk_create(items_to_create)
    print(f"Created {len(items_to_create)} items.")

    print("Creating SubProducts...")
    products = list(Product.objects.all())
    if not products:
        print("No products found! Please run product population first.")
        return

    sub_products_to_create = []
    for i in range(1, 501):
        name = f"SubProduct {random.randint(10000, 99999)} - {i}"
        price = round(random.uniform(10.0, 200.0), 2)
        has_discount = random.choice([True, False])
        discount_price = round(price * 0.8, 2) if has_discount else None
        
        sub_products_to_create.append(
            SubProduct(
                product=random.choice(products),
                name=name,
                price=price,
                discount_price=discount_price,
                description=f"Description for {name}",
                extra_features="Feature 1, Feature 2, Feature 3",
                stock=random.randint(0, 100)
            )
        )
    SubProduct.objects.bulk_create(sub_products_to_create)
    print(f"Created {len(sub_products_to_create)} subproducts.")
    
    print("All data populated successfully.")

if __name__ == '__main__':
    populate()
