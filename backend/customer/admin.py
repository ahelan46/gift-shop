from django.contrib import admin
from .models import CartBoxItem, FooterSettings, OrderBoxItem

admin.site.register(FooterSettings)
admin.site.register(CartBoxItem)
admin.site.register(OrderBoxItem)
