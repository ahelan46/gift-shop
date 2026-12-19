import os
import sys
import django
import shutil
from decimal import Decimal
import random

# Setup Django environment
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gf.settings')
django.setup()

from customer.models import Category, Item, Product, SubProduct, Order

def populate():
    print("Deleting all Orders (foreign key constraints)...")
    Order.objects.all().delete()
    
    print("Deleting all existing Products, SubProducts, Items, and Categories...")
    Product.objects.all().delete()
    SubProduct.objects.all().delete()
    Item.objects.all().delete()
    Category.objects.all().delete()

    print("Copying hamper image to media directories...")
    source_img = r"C:\Users\HP\.gemini\antigravity-ide\brain\6a5a142a-ba3e-4044-8aea-d458a554bbf9\luxury_gift_hamper_1789288215564.jpg"
    
    media_root = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'media')
    os.makedirs(os.path.join(media_root, 'products'), exist_ok=True)
    os.makedirs(os.path.join(media_root, 'categories'), exist_ok=True)
    os.makedirs(os.path.join(media_root, 'items'), exist_ok=True)
    os.makedirs(os.path.join(media_root, 'sub_products'), exist_ok=True)
    
    shutil.copy(source_img, os.path.join(media_root, 'products', 'hamper.jpg'))
    shutil.copy(source_img, os.path.join(media_root, 'categories', 'hamper.jpg'))
    shutil.copy(source_img, os.path.join(media_root, 'items', 'hamper.jpg'))
    shutil.copy(source_img, os.path.join(media_root, 'sub_products', 'hamper.jpg'))

    print("Creating Categories, Items, Products, and SubProducts...")
    
    for i in range(1, 21):
        # 1. Create Category
        cat = Category.objects.create(
            name=f"Luxury Hamper Collection {i}",
            slug=f"luxury-hamper-collection-{i}-{random.randint(1000, 9999)}",
            image="categories/hamper.jpg",
            icon="🎁"
        )
        
        # 2. Create Item for this Category
        item = Item.objects.create(
            category=cat,
            name=f"Gourmet Chocolate Box {i}",
            slug=f"gourmet-chocolate-box-{i}-{random.randint(1000, 9999)}",
            description=f"A delicious selection of gourmet chocolates for box {i}.",
            cost_price=Decimal("500.00"),
            stock=50,
            image="items/hamper.jpg"
        )
        
        # 3. Create Product for this Category
        prod = Product.objects.create(
            category=cat,
            name=f"The Ultimate Grand Hamper {i}",
            slug=f"the-ultimate-grand-hamper-{i}-{random.randint(1000, 9999)}",
            description="A magnificent collection of premium chocolates, fine wine, and luxury treats packaged in a beautiful hand-woven basket.",
            price=Decimal("5999.00"),
            discount_price=Decimal("4999.00"),
            stock=100,
            image_1="products/hamper.jpg",
            image_2="products/hamper.jpg",
            image_3="products/hamper.jpg",
            is_trending=True,
            is_new_arrival=True,
            is_best_seller=True
        )
        
        # 4. Create SubProduct for this Product
        sub = SubProduct.objects.create(
            product=prod,
            name=f"Premium Wine Bottle Add-on {i}",
            price=Decimal("1500.00"),
            discount_price=Decimal("1200.00"),
            description="Add a fine bottle of red wine to your hamper.",
            extra_features="Red Wine, Vintage",
            stock=30,
            image="sub_products/hamper.jpg"
        )

    print("Successfully added 20 new hampers to all models!")

if __name__ == '__main__':
    populate()
