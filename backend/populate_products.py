import os
import django
import random

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gf.settings')
django.setup()

from customer.models import Product, Category
from django.utils.text import slugify

def populate():
    # Ensure there's at least one category
    categories = list(Category.objects.all())
    if not categories:
        category = Category.objects.create(name='Default Category', slug='default-category')
        categories.append(category)

    colors = ['Red', 'Blue', 'Green', 'Yellow', 'Black', 'White', 'Pink', 'Purple']
    occasions = ['Birthday', 'Anniversary', 'Wedding', 'Graduation', 'Valentine', 'None']
    
    print(f"Creating 500 products...")
    
    products_to_create = []
    
    # We will bulk create to make it fast
    for i in range(1, 501):
        name = f"Dummy Product {random.randint(10000, 99999)} - {i}"
        price = round(random.uniform(10.0, 500.0), 2)
        category = random.choice(categories)
        
        products_to_create.append(
            Product(
                category=category,
                name=name,
                slug=slugify(name) + f"-{i}",
                description=f"This is a description for {name}.",
                price=price,
                stock=random.randint(0, 100),
                image_1='products/default.jpg', # Assuming a dummy image
                color=random.choice(colors),
                occasion=random.choice(occasions),
                is_trending=random.choice([True, False]),
                is_new_arrival=random.choice([True, False]),
                is_best_seller=random.choice([True, False]),
            )
        )
        
    Product.objects.bulk_create(products_to_create)
    print("500 products created successfully.")

if __name__ == '__main__':
    populate()
