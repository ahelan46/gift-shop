from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver

class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    phone = models.CharField(max_length=15, blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    profile_pic = models.ImageField(upload_to='profiles/', max_length=500, blank=True, null=True)
    reward_points = models.IntegerField(default=0)

    def __str__(self):
        return f"{self.user.username}'s Profile"

@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        UserProfile.objects.create(user=instance)

@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    if hasattr(instance, 'profile'):
        instance.profile.save()
    else:
        UserProfile.objects.create(user=instance)

class Category(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)
    icon = models.CharField(max_length=50, blank=True, null=True) # e.g. Emoji "🎂", "💍"
    image = models.ImageField(upload_to='categories/', max_length=500, blank=True, null=True)

    class Meta:
        verbose_name_plural = "Categories"

    def __str__(self):
        return self.name

class Product(models.Model):
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='products')
    name = models.CharField(max_length=200)
    slug = models.SlugField(unique=True)
    description = models.TextField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    discount_price = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    stock = models.IntegerField(default=10)
    video_url = models.URLField(blank=True, null=True)
    image_1 = models.ImageField(upload_to='products/', max_length=500, blank=True, null=True)
    image_2 = models.ImageField(upload_to='products/', max_length=500, blank=True, null=True)
    image_3 = models.ImageField(upload_to='products/', max_length=500, blank=True, null=True)
    is_available = models.BooleanField(default=True)
    item_limit = models.PositiveIntegerField(
        default=0,
        help_text="Maximum number of items a customer can add inside this product (0 = unlimited)"
    )
    allowed_items = models.ManyToManyField('Item', blank=True, related_name='allowed_in_products')
    is_customizable = models.BooleanField(default=False)
    occasion = models.CharField(max_length=100, blank=True, null=True) # e.g. "Birthday", "Anniversary"
    color = models.CharField(max_length=50, blank=True, null=True)
    rating = models.DecimalField(max_digits=3, decimal_places=2, default=5.00)
    created_at = models.DateTimeField(auto_now_add=True)
    is_trending = models.BooleanField(default=False)
    is_new_arrival = models.BooleanField(default=True)
    is_best_seller = models.BooleanField(default=False)
    is_personalized = models.BooleanField(default=False)

    def __str__(self):
        return self.name

    @property
    def final_price(self):
        if self.discount_price:
            return self.discount_price
        return self.price

    @property
    def is_in_stock(self):
        return self.is_available and self.stock > 0

class SubProduct(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='sub_products')
    name = models.CharField(max_length=200)
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    discount_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    description = models.TextField(blank=True, null=True)
    extra_features = models.TextField(blank=True, null=True, help_text="Enter features separated by commas or newlines")
    image = models.ImageField(upload_to='sub_products/', max_length=500, blank=True, null=True)
    stock = models.IntegerField(default=10)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.product.name} - {self.name}"

    @property
    def final_price(self):
        if self.discount_price:
            return self.discount_price
        return self.price


class Item(models.Model):
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='items', null=True, blank=True)
    name = models.CharField(max_length=200)
    slug = models.SlugField(unique=True)
    description = models.TextField(blank=True, null=True)
    cost_price = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    stock = models.IntegerField(default=0)
    image = models.ImageField(upload_to='items/', max_length=500, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.name

class ProductReview(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='reviews')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    rating = models.IntegerField(default=5)
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} - {self.product.name} ({self.rating}★)"

class Wishlist(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='wishlist')
    products = models.ManyToManyField(Product, blank=True)

    def __str__(self):
        return f"{self.user.username}'s Wishlist"

class Cart(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='cart', null=True, blank=True)
    session_id = models.CharField(max_length=100, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        if self.user:
            return f"Cart of {self.user.username}"
        return f"Guest Cart {self.session_id}"

class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.CASCADE, null=True, blank=True)
    subproduct = models.ForeignKey(SubProduct, on_delete=models.CASCADE, null=True, blank=True)
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True)
    is_custom_box = models.BooleanField(default=False)
    quantity = models.PositiveIntegerField(default=1)
    
    # Customization parameters
    custom_image = models.ImageField(upload_to='customizations/', max_length=500, blank=True, null=True)
    custom_name = models.CharField(max_length=100, blank=True, null=True)
    custom_message = models.TextField(blank=True, null=True)
    custom_font = models.CharField(max_length=50, blank=True, null=True)
    custom_color = models.CharField(max_length=20, blank=True, null=True)
    variant = models.CharField(max_length=100, blank=True, null=True)
    
    addons = models.ManyToManyField(Item, blank=True, related_name='cart_items')
    addon_subproducts = models.ManyToManyField(SubProduct, blank=True, related_name='addon_cart_items')

    @property
    def display_name(self):
        if self.is_custom_box:
            if self.custom_name:
                return self.custom_name
            if self.category:
                return f"Custom {self.category.name} Box"
            return "Custom Gift Box"
        if self.subproduct:
            return self.subproduct.name
        if self.product:
            return self.product.name
        return "Gift Item"

    def __str__(self):
        return f"{self.quantity} x {self.display_name}"

    @property
    def box_unit_price(self):
        if not self.is_custom_box:
            return 0
        return sum(
            bi.line_total
            for bi in self.box_items.select_related('product', 'subproduct', 'item').all()
        )

    @property
    def total_item_price(self):
        if self.is_custom_box:
            return self.box_unit_price * self.quantity
        addons_total = sum(addon.cost_price for addon in self.addons.all()) + sum(
            sp.final_price for sp in self.addon_subproducts.all()
        )
        if self.subproduct:
            base_price = self.subproduct.discount_price if self.subproduct.discount_price else self.subproduct.price
            # The first unit of the subproduct is already included in the main product's final_price
            # Only charge for additional units, or subtract if quantity is 0 (handled by (0-1) = -1)
            # Actually, since PositiveIntegerField doesn't allow negatives, we should check if quantity is 0
            qty = max(0, self.quantity)
            return (base_price * (qty - 1)) + (addons_total * qty)
        else:
            base_price = self.product.final_price if self.product else 0
            return (base_price + addons_total) * self.quantity


class CartBoxItem(models.Model):
    cart_item = models.ForeignKey(CartItem, on_delete=models.CASCADE, related_name='box_items')
    product = models.ForeignKey(Product, on_delete=models.CASCADE, null=True, blank=True)
    subproduct = models.ForeignKey(SubProduct, on_delete=models.CASCADE, null=True, blank=True)
    item = models.ForeignKey(Item, on_delete=models.CASCADE, null=True, blank=True)
    quantity = models.PositiveIntegerField(default=1)

    @property
    def item_name(self):
        if self.subproduct:
            return self.subproduct.name
        if self.item:
            return self.item.name
        if self.product:
            return self.product.name
        return "Item"

    @property
    def unit_price(self):
        if self.subproduct:
            return self.subproduct.final_price
        if self.item:
            return self.item.cost_price
        if self.product:
            return self.product.final_price
        return 0

    def __str__(self):
        return f"{self.quantity} x {self.item_name} in {self.cart_item.display_name}"

    @property
    def line_total(self):
        return self.unit_price * self.quantity

class Order(models.Model):
    STATUS_CHOICES = (
        ('Order Confirmed', 'Order Confirmed'),
        ('Customization Started', 'Customization Started'),
        ('Printing', 'Printing'),
        ('Packing', 'Packing'),
        ('Shipped', 'Shipped'),
        ('Out for Delivery', 'Out for Delivery'),
        ('Delivered', 'Delivered'),
    )
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='orders', null=True, blank=True)
    session_id = models.CharField(max_length=100, null=True, blank=True)
    full_name = models.CharField(max_length=200)
    phone = models.CharField(max_length=15)
    address = models.TextField()
    delivery_date = models.DateField(blank=True, null=True)
    gift_wrap = models.BooleanField(default=False)
    gift_message = models.TextField(blank=True, null=True)
    payment_method = models.CharField(max_length=50, default='UPI')
    payment_status = models.CharField(max_length=50, default='Pending')
    razorpay_order_id = models.CharField(max_length=100, blank=True, null=True)
    razorpay_payment_id = models.CharField(max_length=100, blank=True, null=True)
    razorpay_signature = models.CharField(max_length=255, blank=True, null=True)
    status = models.CharField(max_length=50, choices=STATUS_CHOICES, default='Order Confirmed')
    estimated_delivery = models.DateField(blank=True, null=True)
    tracking_number = models.CharField(max_length=100, blank=True, null=True)
    delivery_partner = models.CharField(max_length=100, blank=True, null=True)
    total_price = models.DecimalField(max_digits=10, decimal_places=2, default=0.0)
    points_redeemed = models.IntegerField(default=0)
    points_discount = models.DecimalField(max_digits=10, decimal_places=2, default=0.0)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Order #{self.id} by {self.full_name}"

class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.CASCADE, null=True, blank=True)
    subproduct = models.ForeignKey(SubProduct, on_delete=models.CASCADE, null=True, blank=True)
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True)
    is_custom_box = models.BooleanField(default=False)
    quantity = models.PositiveIntegerField(default=1)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    
    # Customization copy
    custom_image = models.ImageField(upload_to='customizations/', max_length=500, blank=True, null=True)
    custom_name = models.CharField(max_length=100, blank=True, null=True)
    custom_message = models.TextField(blank=True, null=True)
    custom_font = models.CharField(max_length=50, blank=True, null=True)
    custom_color = models.CharField(max_length=20, blank=True, null=True)
    variant = models.CharField(max_length=100, blank=True, null=True)

    @property
    def display_name(self):
        if self.is_custom_box:
            if self.custom_name:
                return self.custom_name
            if self.category:
                return f"Custom {self.category.name} Box"
            return "Custom Gift Box"
        if self.subproduct:
            return self.subproduct.name
        if self.product:
            return self.product.name
        return "Gift Item"

    def __str__(self):
        return f"{self.quantity} x {self.display_name} in Order #{self.order.id}"

    @property
    def total_item_price(self):
        return self.price * self.quantity


class OrderBoxItem(models.Model):
    order_item = models.ForeignKey(OrderItem, on_delete=models.CASCADE, related_name='box_items')
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True, blank=True)
    subproduct = models.ForeignKey(SubProduct, on_delete=models.SET_NULL, null=True, blank=True)
    item = models.ForeignKey(Item, on_delete=models.SET_NULL, null=True, blank=True)
    product_name = models.CharField(max_length=200)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField(default=1)

    def __str__(self):
        return f"{self.quantity} x {self.product_name} in Order #{self.order_item.order.id}"

    @property
    def line_total(self):
        return self.unit_price * self.quantity

class GiftReminder(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reminders')
    name = models.CharField(max_length=100)
    relationship = models.CharField(max_length=50) # Friend, Parent, Spouse, Partner, Colleague
    occasion = models.CharField(max_length=50) # Birthday, Anniversary, Mother's Day, Father's Day
    date = models.DateField()
    reminded = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.occasion} reminder for {self.name} ({self.relationship})"

class FAQ(models.Model):
    question = models.TextField()
    answer = models.TextField()

    def __str__(self):
        return self.question

class Notification(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    title = models.CharField(max_length=200)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title

class Coupon(models.Model):
    code = models.CharField(max_length=20, unique=True)
    discount_percent = models.IntegerField(default=10)
    max_uses = models.IntegerField(default=100)
    used_count = models.IntegerField(default=0)
    valid_from = models.DateField()
    valid_until = models.DateField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.code} ({self.discount_percent}% off)"

    @property
    def is_valid(self):
        from datetime import date
        today = date.today()
        return self.is_active and self.valid_from <= today <= self.valid_until and self.used_count < self.max_uses

class CalendarEvent(models.Model):
    EVENT_TYPES = (
        ('delivery', 'Delivery Schedule'),
        ('festival', 'Festival Offer'),
        ('launch', 'Product Launch'),
        ('meeting', 'Staff Meeting'),
        ('other', 'Other'),
    )
    title = models.CharField(max_length=200)
    event_type = models.CharField(max_length=20, choices=EVENT_TYPES, default='other')
    date = models.DateField()
    description = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.title} ({self.date})"

class StoreReview(models.Model):
    """Manager-moderated product reviews"""
    product_review = models.OneToOneField(ProductReview, on_delete=models.CASCADE, related_name='store_review')
    is_approved = models.BooleanField(default=False)
    manager_reply = models.TextField(blank=True, null=True)
    replied_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"StoreReview for {self.product_review}"


class HeroSlide(models.Model):
    """Manager-controlled hero carousel banners for the customer storefront."""
    title = models.CharField(max_length=200, default='Thoughtful Gifts, Handpicked for Them.')
    description = models.TextField(
        blank=True,
        default='Discover curated trays, and build your own unique happiness box.'
    )
    image = models.ImageField(upload_to='hero_slides/', max_length=500)
    primary_btn_text = models.CharField(max_length=60, blank=True, default='SHOP CURATED TRAYS')
    primary_btn_url = models.CharField(max_length=255, blank=True, default='/shop/?q=hamper')
    secondary_btn_text = models.CharField(max_length=60, blank=True, default='BUILD YOUR OWN BOX')
    secondary_btn_url = models.CharField(max_length=255, blank=True, default='/shop/?customizable=yes')
    display_order = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['display_order', '-created_at']

    def __str__(self):
        return self.title


class FooterSettings(models.Model):
    """Singleton settings for the storefront footer, editable from the Manager Dashboard."""
    # Brand / Studio About
    brand_name = models.CharField(max_length=120, default='KAVS GIFT STUDIO')
    brand_tagline = models.CharField(
        max_length=200,
        blank=True,
        default='Thoughtful Gifts, Handpicked for Them.'
    )
    brand_description = models.TextField(
        blank=True,
        default='Curated luxury hampers, floral bouquets, and bespoke personalized keepsakes crafted with care for every celebration.'
    )

    # Column 1 Links (Shop & Collections)
    col1_title = models.CharField(max_length=100, blank=True, default='Shop & Collections')
    col1_link1_label = models.CharField(max_length=100, blank=True, default='Shop All Gifts')
    col1_link1_url = models.CharField(max_length=255, blank=True, default='/shop/')
    col1_link2_label = models.CharField(max_length=100, blank=True, default='Curated Hampers')
    col1_link2_url = models.CharField(max_length=255, blank=True, default='/shop/?q=hamper')
    col1_link3_label = models.CharField(max_length=100, blank=True, default='Bouquets')
    col1_link3_url = models.CharField(max_length=255, blank=True, default='/shop/?category=bouquets')
    col1_link4_label = models.CharField(max_length=100, blank=True, default='Build Your Own Box')
    col1_link4_url = models.CharField(max_length=255, blank=True, default='/build-your-own-box/')
    col1_link5_label = models.CharField(max_length=100, blank=True, default='AI Gift Finder')
    col1_link5_url = models.CharField(max_length=255, blank=True, default='/ai-gift-finder/')

    # Column 2 Links (Customer Care)
    col2_title = models.CharField(max_length=100, blank=True, default='Customer Care')
    col2_link1_label = models.CharField(max_length=100, blank=True, default='My Account')
    col2_link1_url = models.CharField(max_length=255, blank=True, default='/profile/')
    col2_link2_label = models.CharField(max_length=100, blank=True, default='My Orders')
    col2_link2_url = models.CharField(max_length=255, blank=True, default='/my-orders/')
    col2_link3_label = models.CharField(max_length=100, blank=True, default='Date Reminders')
    col2_link3_url = models.CharField(max_length=255, blank=True, default='/reminders/')
    col2_link4_label = models.CharField(max_length=100, blank=True, default='FAQs')
    col2_link4_url = models.CharField(max_length=255, blank=True, default='/faq/')
    col2_link5_label = models.CharField(max_length=100, blank=True, default='About Us & Contact')
    col2_link5_url = models.CharField(max_length=255, blank=True, default='/contact/')

    # Contact & Studio Details
    contact_title = models.CharField(max_length=100, blank=True, default='Visit & Contact Us')
    address_line_1 = models.CharField(max_length=255, blank=True, default='Dhanvantari Nagar')
    address_line_2 = models.CharField(max_length=255, blank=True, default='Puducherry, Tamil Nadu 605006')
    phone_number = models.CharField(max_length=50, blank=True, default='+91 98765 43210')
    contact_email = models.CharField(max_length=120, blank=True, default='contact@kavsgifts.com')
    opening_hours = models.CharField(max_length=150, blank=True, default='Mon - Sat: 10:00 AM - 07:00 PM')
    extra_note = models.CharField(max_length=255, blank=True, default='Custom & Corporate Bulk Orders Welcome')

    # Social Media Channels
    social_title = models.CharField(max_length=100, blank=True, default='Connect With Us')
    instagram_label = models.CharField(max_length=120, blank=True, default='@kavsgiftstudio')
    instagram_url = models.CharField(max_length=300, blank=True, default='https://www.instagram.com/')
    whatsapp_label = models.CharField(max_length=120, blank=True, default='+91 98765 43210')
    whatsapp_url = models.CharField(
        max_length=300,
        blank=True,
        default="https://wa.me/919876543210?text=Hi%20Kavs%20Gift%20Studio,%20I'd%20like%20to%20inquire%20about%20a%20customized%20gift!"
    )
    mail_label = models.CharField(max_length=120, blank=True, default='contact@kavsgifts.com')
    mail_url = models.CharField(max_length=300, blank=True, default='mailto:contact@kavsgifts.com')
    facebook_label = models.CharField(max_length=120, blank=True, default='Kavs Gift Studio')
    facebook_url = models.CharField(max_length=300, blank=True, default='https://www.facebook.com/')
    threads_label = models.CharField(max_length=120, blank=True, default='@kavsgiftstudio')
    threads_url = models.CharField(max_length=300, blank=True, default='https://www.threads.net/')

    # Bottom Bar
    copyright_text = models.CharField(
        max_length=255,
        blank=True,
        default='© 2026 Kavs Gift Studio. All rights reserved.'
    )
    bottom_tagline = models.CharField(
        max_length=255,
        blank=True,
        default='Handcrafted with love in Puducherry'
    )
    bottom_link1_label = models.CharField(max_length=100, blank=True, default='FAQs')
    bottom_link1_url = models.CharField(max_length=255, blank=True, default='/faq/')
    bottom_link2_label = models.CharField(max_length=100, blank=True, default='Contact Us')
    bottom_link2_url = models.CharField(max_length=255, blank=True, default='/contact/')

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Footer Settings'
        verbose_name_plural = 'Footer Settings'

    def __str__(self):
        return f"Footer Settings ({self.brand_name})"

    @classmethod
    def get_solo(cls):
        obj = cls.objects.first()
        if obj is None:
            obj = cls.objects.create()
        return obj

    def col1_links(self):
        return self._collect_links('col1')

    def col2_links(self):
        return self._collect_links('col2')

    def _collect_links(self, prefix):
        links = []
        for idx in range(1, 6):
            label = (getattr(self, f'{prefix}_link{idx}_label', '') or '').strip()
            url = (getattr(self, f'{prefix}_link{idx}_url', '') or '').strip() or '#'
            if label:
                links.append({'label': label, 'url': url})
        return links

    def social_links(self):
        channels = [
            ('instagram', 'Instagram', self.instagram_label, self.instagram_url),
            ('whatsapp', 'WhatsApp', self.whatsapp_label, self.whatsapp_url),
            ('mail', 'Email', self.mail_label, self.mail_url),
            ('facebook', 'Facebook', self.facebook_label, self.facebook_url),
            ('threads', 'Threads', self.threads_label, self.threads_url),
        ]
        result = []
        for key, name, label, url in channels:
            clean_label = (label or '').strip()
            clean_url = (url or '').strip()
            if clean_label or clean_url:
                if key == 'mail' and clean_url and '@' in clean_url and not clean_url.startswith('mailto:'):
                    clean_url = f'mailto:{clean_url}'
                result.append({
                    'key': key,
                    'name': name,
                    'label': clean_label or name,
                    'url': clean_url or '#',
                })
        return result

# Auto-calculate Product price and stock based on SubProducts
@receiver(post_save, sender=SubProduct)
@receiver(post_delete, sender=SubProduct)
def update_product_totals(sender, instance, **kwargs):
    product = instance.product
    sub_products = product.sub_products.all()
    
    if not sub_products.exists():
        product.stock = 0
        product.price = 0.00
        product.discount_price = None
        product.save()
        return

    total_stock = 0
    total_price = 0
    total_discount = 0
    has_discount = False

    for sp in sub_products:
        total_stock += sp.stock
        total_price += sp.price
        if sp.discount_price:
            total_discount += sp.discount_price
            has_discount = True
        else:
            total_discount += sp.price
            
    product.stock = total_stock
    product.price = total_price
    if has_discount:
        product.discount_price = total_discount
    else:
        product.discount_price = None
        
    product.save()
