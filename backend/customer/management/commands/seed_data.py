import os
from datetime import datetime, timedelta
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.utils.text import slugify
from customer.models import Category, Product, ProductReview, UserProfile, Order, OrderItem, Wishlist, GiftReminder, FAQ, Notification
from PIL import Image, ImageDraw, ImageFont

class Command(BaseCommand):
    help = 'Seeds the database with categories, products, orders, reminders, FAQs, and a test user.'

    def handle(self, *args, **kwargs):
        self.stdout.write("Starting database seeding...")

        # 1. Create Users
        self.stdout.write("Creating users...")
        admin_user, created = User.objects.get_or_create(
            username='admin',
            email='admin@kavsgifts.com',
            is_staff=True,
            is_superuser=True
        )
        if created:
            admin_user.set_password('admin123')
            admin_user.save()
            self.stdout.write("Created superuser: admin / admin123")

        jeeva_user, created = User.objects.get_or_create(
            username='jeeva',
            email='jeeva@gmail.com'
        )
        if created:
            jeeva_user.set_password('password123')
            jeeva_user.save()
            self.stdout.write("Created customer user: jeeva / password123")

        # Set up User Profile for Jeeva
        profile = jeeva_user.profile
        profile.phone = "9876543210"
        profile.address = "No. 45, Rosewood Street, Creative Enclave, Chennai - 600028"
        profile.reward_points = 240
        profile.save()

        # Helper to create mock images using PIL
        media_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))), 'media')
        os.makedirs(os.path.join(media_dir, 'products'), exist_ok=True)
        os.makedirs(os.path.join(media_dir, 'categories'), exist_ok=True)
        os.makedirs(os.path.join(media_dir, 'profiles'), exist_ok=True)

        def generate_mock_image(name, text, bg_color, size=(600, 600)):
            filepath = os.path.join(media_dir, name)
            if not os.path.exists(filepath):
                # Create gradient or solid image
                img = Image.new('RGB', size, color=bg_color)
                draw = ImageDraw.Draw(img)
                
                # Draw some simple patterns to make it look nicer
                draw.rectangle([20, 20, size[0]-20, size[1]-20], outline=(255, 255, 255), width=3)
                draw.ellipse([size[0]/2 - 100, size[1]/2 - 100, size[0]/2 + 100, size[1]/2 + 100], outline=(255, 255, 255), width=2)
                
                # Draw text
                # Try loading default font or system font
                try:
                    font = ImageFont.truetype("arial.ttf", 40)
                except IOError:
                    font = ImageFont.load_default()
                
                # Get text box
                text_w = 200
                text_h = 40
                draw.text(((size[0] - text_w)/2, (size[1] - text_h)/2), text, fill=(255, 255, 255), font=font)
                img.save(filepath)
            return name

        # 2. Create Categories
        self.stdout.write("Creating categories...")
        categories_data = [
            ("Birthday Gifts", "birthday-gifts", "🎂", "#e84393"),
            ("Anniversary Gifts", "anniversary-gifts", "🎉", "#6c5ce7"),
            ("Wedding Gifts", "wedding-gifts", "💍", "#fdcb6e"),
            ("Couple Gifts", "couple-gifts", "👩‍❤️‍👨", "#ff7675"),
            ("Corporate Gifts", "corporate-gifts", "🎁", "#0984e3"),
            ("Photo Frames", "photo-frames", "🖼️", "#00b894"),
            ("LED Lamps", "led-lamps", "💡", "#ffeaa7"),
            ("Mugs", "mugs", "☕", "#a4b0be"),
            ("Cushions", "cushions", "🛋️", "#747d8c"),
            ("Resin Gifts", "resin-gifts", "✨", "#2f3542"),
            ("Flowers", "flowers", "💐", "#ff6b81"),
            ("Gift Hampers", "gift-hampers", "🧺", "#ffa502"),
        ]

        categories = {}
        for name, slug, icon, color in categories_data:
            cat_img_path = generate_mock_image(f'categories/{slug}.jpg', name, color)
            cat, _ = Category.objects.get_or_create(
                slug=slug,
                defaults={
                    'name': name,
                    'icon': icon,
                    'image': cat_img_path
                }
            )
            categories[slug] = cat

        # 3. Create Products
        self.stdout.write("Creating products...")
        products_data = [
            # Customizable items
            {
                'category': 'photo-frames',
                'name': 'Custom LED Photo Frame',
                'slug': 'custom-led-photo-frame',
                'description': 'A premium, warm-glowing acrylic LED photo frame engraved with your chosen picture and names. It sits elegantly on a wooden base with a USB controller.',
                'price': 1200.00,
                'discount_price': 999.00,
                'stock': 25,
                'is_customizable': True,
                'is_personalized': True,
                'is_trending': True,
                'is_new_arrival': False,
                'is_best_seller': True,
                'occasion': 'Anniversary',
                'color': 'Warm White',
                'bg': '#2d3436'
            },
            {
                'category': 'mugs',
                'name': 'Personalized Coffee Mug',
                'slug': 'personalized-coffee-mug',
                'description': 'Start your morning with memories! High-quality 330ml ceramic mug customizable with a photo, a name, and a short sweet message. Microwave and dishwasher safe.',
                'price': 399.00,
                'discount_price': 299.00,
                'stock': 100,
                'is_customizable': True,
                'is_personalized': True,
                'is_trending': True,
                'is_new_arrival': True,
                'is_best_seller': False,
                'occasion': 'Birthday',
                'color': 'White',
                'bg': '#eccc68'
            },
            {
                'category': 'cushions',
                'name': 'Personalized Photo Cushion',
                'slug': 'personalized-photo-cushion',
                'description': 'Add comfort and memories to your living space. Soft square cushion with premium satin printing on the front. Includes filler.',
                'price': 499.00,
                'discount_price': 399.00,
                'stock': 40,
                'is_customizable': True,
                'is_personalized': True,
                'is_trending': True,
                'is_new_arrival': False,
                'is_best_seller': False,
                'occasion': 'Anniversary',
                'color': 'Crimson Red',
                'bg': '#ff4757'
            },
            {
                'category': 'resin-gifts',
                'name': 'Ocean Wave Resin Clock',
                'slug': 'ocean-wave-resin-clock',
                'description': 'Beautifully hand-crafted wall clock with actual marine sands and layered epoxy resin matching ocean waves. Add custom metallic names on the surface.',
                'price': 2200.00,
                'discount_price': 1799.00,
                'stock': 5,
                'is_customizable': True,
                'is_personalized': True,
                'is_trending': False,
                'is_new_arrival': True,
                'is_best_seller': True,
                'occasion': 'Wedding',
                'color': 'Ocean Blue',
                'bg': '#1e90ff'
            },
            {
                'category': 'corporate-gifts',
                'name': 'Executive Diary & Pen Combo',
                'slug': 'executive-diary-pen-combo',
                'description': 'Premium corporate gift hamper consisting of a leatherette journal diary and a sleek metallic rollerball pen, both engraved with the recipient\'s name.',
                'price': 1500.00,
                'discount_price': 1299.00,
                'stock': 50,
                'is_customizable': True,
                'is_personalized': True,
                'is_trending': False,
                'is_new_arrival': True,
                'is_best_seller': False,
                'occasion': 'Corporate',
                'color': 'Classic Black',
                'bg': '#2f3542'
            },
            # Standard items (Non-customizable)
            {
                'category': 'gift-hampers',
                'name': 'Gourmet Chocolate & Dry Fruits Hamper',
                'slug': 'gourmet-chocolate-dry-fruits-hamper',
                'description': 'A luxurious gift basket packed with artisanal chocolates, premium salted almonds, cashews, and a personalized greeting card.',
                'price': 1499.00,
                'discount_price': 1199.00,
                'stock': 15,
                'is_customizable': False,
                'is_personalized': False,
                'is_trending': False,
                'is_new_arrival': False,
                'is_best_seller': True,
                'occasion': 'Festival',
                'color': 'Gold',
                'bg': '#ffa502'
            },
            {
                'category': 'flowers',
                'name': 'Luxurious Red Roses Bouquet',
                'slug': 'luxurious-red-roses-bouquet',
                'description': 'A stunning bouquet of 24 fresh, hand-picked red roses wrapped in premium black paper with a red ribbon.',
                'price': 899.00,
                'discount_price': 799.00,
                'stock': 20,
                'is_customizable': False,
                'is_personalized': False,
                'is_trending': True,
                'is_new_arrival': True,
                'is_best_seller': False,
                'occasion': 'Couple',
                'color': 'Red',
                'bg': '#ff4757'
            },
            {
                'category': 'led-lamps',
                'name': 'Magic LED Mirror Frame',
                'slug': 'magic-led-mirror-frame',
                'description': 'A magic circular mirror that displays your personalized photo inside when you turn on the LED lights! Works via USB or AA batteries.',
                'price': 899.00,
                'discount_price': 699.00,
                'stock': 35,
                'is_customizable': True,
                'is_personalized': True,
                'is_trending': True,
                'is_new_arrival': False,
                'is_best_seller': True,
                'occasion': 'Birthday',
                'color': 'White',
                'bg': '#70a1ff'
            },
        ]

        db_products = []
        for pdata in products_data:
            cat = categories[pdata['category']]
            img1 = generate_mock_image(f'products/{pdata["slug"]}_1.jpg', pdata['name'] + " (1)", pdata['bg'])
            img2 = generate_mock_image(f'products/{pdata["slug"]}_2.jpg', pdata['name'] + " (2)", pdata['bg'])
            img3 = generate_mock_image(f'products/{pdata["slug"]}_3.jpg', pdata['name'] + " (3)", pdata['bg'])
            
            p, _ = Product.objects.get_or_create(
                slug=pdata['slug'],
                defaults={
                    'category': cat,
                    'name': pdata['name'],
                    'description': pdata['description'],
                    'price': pdata['price'],
                    'discount_price': pdata['discount_price'],
                    'stock': pdata['stock'],
                    'image_1': img1,
                    'image_2': img2,
                    'image_3': img3,
                    'is_customizable': pdata['is_customizable'],
                    'is_personalized': pdata['is_personalized'],
                    'is_trending': pdata['is_trending'],
                    'is_new_arrival': pdata['is_new_arrival'],
                    'is_best_seller': pdata['is_best_seller'],
                    'occasion': pdata['occasion'],
                    'color': pdata['color'],
                    'rating': 4.80 if pdata['is_best_seller'] else 4.50
                }
            )
            db_products.append(p)

        # 4. Create Reviews
        self.stdout.write("Creating product reviews...")
        review_users = []
        for uname in ['sneha', 'rahul', 'priya', 'arun']:
            u, _ = User.objects.get_or_create(username=uname, email=f"{uname}@gmail.com")
            review_users.append(u)

        reviews_pool = [
            "Absolutely beautiful! The customized LED frame arrived on time and the light is so warm.",
            "Great mug. The print quality is very sharp and it holds up in the microwave nicely.",
            "Such a romantic cushion, my partner loved it! Very soft material.",
            "Stunning resin work. Definitely worth the price. Will buy again!",
            "Professional packing and elegant engraving. Best corporate gift ever."
        ]

        for idx, p in enumerate(db_products):
            # Add 2 reviews per product
            ProductReview.objects.get_or_create(
                product=p,
                user=review_users[idx % len(review_users)],
                defaults={
                    'rating': 5 if idx % 2 == 0 else 4,
                    'comment': reviews_pool[idx % len(reviews_pool)]
                }
            )

        # 5. Populate Wishlist for Jeeva (8 items to match dashboard description)
        self.stdout.write("Populating Jeeva's wishlist (8 products)...")
        wishlist, _ = Wishlist.objects.get_or_create(user=jeeva_user)
        for p in db_products:
            wishlist.products.add(p)

        # 6. Populate Orders for Jeeva (12 total, 2 pending, 10 completed)
        self.stdout.write("Populating Jeeva's orders (12 orders: 10 completed, 2 pending)...")
        
        # 10 Delivered Orders
        for idx in range(1, 11):
            order_date = datetime.now() - timedelta(days=idx * 15)
            order, created = Order.objects.get_or_create(
                id=idx,
                defaults={
                    'user': jeeva_user,
                    'full_name': 'Jeeva',
                    'phone': '9876543210',
                    'address': 'No. 45, Rosewood Street, Creative Enclave, Chennai - 600028',
                    'delivery_date': order_date + timedelta(days=4),
                    'payment_method': 'UPI' if idx % 2 == 0 else 'Card',
                    'payment_status': 'Completed',
                    'status': 'Delivered',
                    'total_price': 399.00 * idx,
                    'created_at': order_date
                }
            )
            if created:
                OrderItem.objects.create(
                    order=order,
                    product=db_products[idx % len(db_products)],
                    quantity=1,
                    price=db_products[idx % len(db_products)].final_price
                )

        # 2 Active/Pending Orders
        active_order_data = [
            ('Order Confirmed', datetime.now() - timedelta(hours=6)),
            ('Customization Started', datetime.now() - timedelta(days=1)),
        ]
        for idx, (status, order_date) in enumerate(active_order_data, start=11):
            order, created = Order.objects.get_or_create(
                id=idx,
                defaults={
                    'user': jeeva_user,
                    'full_name': 'Jeeva',
                    'phone': '9876543210',
                    'address': 'No. 45, Rosewood Street, Creative Enclave, Chennai - 600028',
                    'payment_method': 'UPI',
                    'payment_status': 'Completed',
                    'status': status,
                    'estimated_delivery': datetime.now().date() + timedelta(days=3),
                    'tracking_number': f'KAVSGIFT{1000 + idx}',
                    'delivery_partner': 'Delhivery',
                    'total_price': 1200.00,
                    'created_at': order_date
                }
            )
            if created:
                # Add customizable product
                OrderItem.objects.create(
                    order=order,
                    product=db_products[0], # Custom LED Frame
                    quantity=1,
                    price=db_products[0].final_price,
                    custom_name="Jeeva & Sneha",
                    custom_message="Together Forever",
                    custom_font="Playfair Display",
                    custom_color="#FFD700"
                )

        # 7. Create FAQs
        self.stdout.write("Creating FAQs...")
        faqs = [
            ("How long is delivery?", "Standard delivery takes 3-5 business days. Express delivery is available for select locations taking 1-2 business days."),
            ("Can I customize products?", "Yes! We specialize in customized gifts. You can upload images, enter names, add custom messages, and choose fonts on the customization page of any customizable product."),
            ("What payment methods are accepted?", "We accept UPI (GPay, PhonePe, Paytm), Credit/Debit Cards, Net Banking, and Cash on Delivery (COD)."),
            ("Can I cancel an order?", "Customized orders can only be cancelled within 2 hours of placement because printing/engraving starts immediately. Standard orders can be cancelled before dispatch."),
            ("Do you offer gift wrapping?", "Yes, we offer premium gift wrapping. You can select the Gift Wrap option during checkout and write a custom message to be printed on a card.")
        ]
        for q, a in faqs:
            FAQ.objects.get_or_create(question=q, answer=a)

        # 8. Create Gift Reminders
        self.stdout.write("Creating gift reminders...")
        reminders = [
            ("Mom", "Parent", "Birthday Reminder", datetime.now().date() + timedelta(days=25)),
            ("Sneha", "Spouse", "Anniversary Reminder", datetime.now().date() + timedelta(days=90)),
            ("Rahul", "Friend", "Birthday Reminder", datetime.now().date() + timedelta(days=12)),
            ("Dad", "Parent", "Father's Day Reminder", datetime.now().date() + timedelta(days=150)),
        ]
        for name, rel, occ, date in reminders:
            GiftReminder.objects.get_or_create(
                user=jeeva_user,
                name=name,
                relationship=rel,
                occasion=occ,
                date=date
            )

        # 9. Create Notifications
        self.stdout.write("Creating notifications...")
        notifications = [
            ("Order Shipped! 🚚", "Your order #10 of Personalized Coffee Mug has been shipped. Track it using tracking number KAVSGIFT1010."),
            ("Welcome to Loyalty Club! 🎉", "You have earned 240 reward points on your previous purchases! You can redeem them for flat discounts during checkout."),
            ("Customization Started! 🎨", "Customization has begun on your order #12 (Custom LED Photo Frame). Our design team is working on your piece."),
        ]
        for title, msg in notifications:
            Notification.objects.get_or_create(
                user=jeeva_user,
                title=title,
                message=msg
            )

        # 10. Seed 30 extra customers with realistic orders for BI dashboard
        self.stdout.write("Seeding 30 extra customers and bulk orders for BI charts...")
        from customer.models import Coupon, CalendarEvent, StoreReview
        import random

        extra_names = [
            ('rahul', 'rahul@gmail.com'), ('priya', 'priya@gmail.com'),
            ('karthik', 'karthik@gmail.com'), ('meena', 'meena@gmail.com'),
            ('arjun', 'arjun@gmail.com'), ('divya', 'divya@gmail.com'),
            ('surya', 'surya@gmail.com'), ('kavitha', 'kavitha@gmail.com'),
            ('vijay', 'vijay@gmail.com'), ('ananya', 'ananya@gmail.com'),
            ('ravi', 'ravi@gmail.com'), ('sita', 'sita@gmail.com'),
            ('kumar', 'kumar@gmail.com'), ('lakshmi', 'lakshmi@gmail.com'),
            ('mani', 'mani@gmail.com'), ('preethi', 'preethi@gmail.com'),
            ('arun', 'arun@gmail.com'), ('asha', 'asha@gmail.com'),
            ('deepak', 'deepak@gmail.com'), ('geetha', 'geetha@gmail.com'),
            ('hari', 'hari@gmail.com'), ('iyshwarya', 'iyshwarya@gmail.com'),
            ('janani', 'janani@gmail.com'), ('kavin', 'kavin@gmail.com'),
            ('logesh', 'logesh@gmail.com'), ('madhu', 'madhu@gmail.com'),
            ('nirmala', 'nirmala@gmail.com'), ('oviya', 'oviya@gmail.com'),
            ('pavithra', 'pavithra@gmail.com'), ('queen', 'queen@gmail.com'),
        ]

        all_products = list(db_products)
        statuses = ['Order Confirmed', 'Customization Started', 'Printing',
                    'Packing', 'Shipped', 'Out for Delivery', 'Delivered', 'Delivered', 'Delivered']
        payment_methods = ['UPI', 'Card', 'Net Banking', 'UPI', 'UPI']

        extra_users = []
        for uname, email in extra_names:
            u, _ = User.objects.get_or_create(username=uname, email=email)
            if _:
                u.set_password('pass123')
                u.save()
            extra_users.append(u)

        # Create bulk orders across the past 12 months
        order_id_counter = Order.objects.count() + 1
        for idx, user in enumerate(extra_users):
            n_orders = random.randint(3, 12)
            for i in range(n_orders):
                days_ago = random.randint(1, 365)
                order_date = datetime.now() - timedelta(days=days_ago)
                product = random.choice(all_products)
                qty = random.randint(1, 3)
                price = float(product.final_price) * qty
                status = random.choice(statuses)
                order, created = Order.objects.get_or_create(
                    id=order_id_counter,
                    defaults={
                        'user': user,
                        'full_name': user.username.title(),
                        'phone': f'98{random.randint(10000000, 99999999)}',
                        'address': f'{random.randint(1, 200)} Studio Road, Chennai',
                        'payment_method': random.choice(payment_methods),
                        'payment_status': 'Completed' if status == 'Delivered' else 'Completed',
                        'status': status,
                        'total_price': price,
                        'created_at': order_date,
                    }
                )
                if created:
                    OrderItem.objects.create(
                        order=order,
                        product=product,
                        quantity=qty,
                        price=product.final_price,
                        custom_name=f'{user.username.title()} Gift' if product.is_customizable else '',
                        custom_message='With Love' if product.is_customizable else '',
                    )
                order_id_counter += 1

        # 11. Create Coupons
        self.stdout.write("Creating coupons...")
        from datetime import date as d
        coupons_data = [
            ('DIWALI25', 25, 200, d(2026, 1, 1), d(2026, 12, 31), True),
            ('NEWUSER15', 15, 500, d(2026, 1, 1), d(2026, 12, 31), True),
            ('WEDDING20', 20, 50, d(2026, 7, 1), d(2026, 9, 30), True),
            ('FLAT10', 10, 1000, d(2026, 1, 1), d(2026, 12, 31), True),
            ('SUMMER30', 30, 100, d(2026, 4, 1), d(2026, 6, 30), False),
        ]
        for code, pct, max_uses, vf, vu, active in coupons_data:
            Coupon.objects.get_or_create(
                code=code,
                defaults={
                    'discount_percent': pct,
                    'max_uses': max_uses,
                    'valid_from': vf,
                    'valid_until': vu,
                    'is_active': active,
                    'used_count': random.randint(5, 50),
                }
            )

        # 12. Create Calendar Events
        self.stdout.write("Creating calendar events...")
        events_data = [
            ('Diwali Festival Sale', 'festival', d(2026, 10, 20), 'Run 25% offer on all LED frames'),
            ('Christmas Hamper Launch', 'launch', d(2026, 12, 15), 'Launch new Christmas Gift Hamper collection'),
            ('Bulk Delivery Dispatch', 'delivery', d(2026, 7, 25), 'Dispatch 80+ pending personalized mugs'),
            ('Monthly Staff Meeting', 'meeting', d(2026, 8, 1), 'Review July sales and customer feedback'),
            ('Valentine Product Launch', 'launch', d(2027, 2, 7), 'New couple gift frames collection going live'),
            ('Pongal Sale', 'festival', d(2027, 1, 14), 'Tamil festival - 20% off everything'),
        ]
        for title, etype, edate, desc in events_data:
            CalendarEvent.objects.get_or_create(
                title=title,
                defaults={'event_type': etype, 'date': edate, 'description': desc}
            )

        self.stdout.write(self.style.SUCCESS("Database seeded successfully with BI dashboard data!"))

