def _media_path(field):
    if not field:
        return ''
    name = getattr(field, 'name', '') or ''
    if isinstance(name, str) and name.startswith(('http://', 'https://', 'data:')):
        return name
    try:
        return field.url
    except Exception:
        return ''


def serialize_footer(footer):
    return {
        'brand_name': footer.brand_name,
        'brand_tagline': footer.brand_tagline,
        'brand_description': footer.brand_description,
        'col1_title': footer.col1_title,
        'col1_links': footer.col1_links(),
        'col1_raw': [
            {
                'label': getattr(footer, f'col1_link{i}_label', ''),
                'url': getattr(footer, f'col1_link{i}_url', ''),
            }
            for i in range(1, 6)
        ],
        'col2_title': footer.col2_title,
        'col2_links': footer.col2_links(),
        'col2_raw': [
            {
                'label': getattr(footer, f'col2_link{i}_label', ''),
                'url': getattr(footer, f'col2_link{i}_url', ''),
            }
            for i in range(1, 6)
        ],
        'contact_title': footer.contact_title,
        'address_line_1': footer.address_line_1,
        'address_line_2': footer.address_line_2,
        'phone_number': footer.phone_number,
        'contact_email': footer.contact_email,
        'opening_hours': footer.opening_hours,
        'extra_note': footer.extra_note,
        'social_title': footer.social_title,
        'social_links': footer.social_links(),
        'instagram_label': footer.instagram_label,
        'instagram_url': footer.instagram_url,
        'whatsapp_label': footer.whatsapp_label,
        'whatsapp_url': footer.whatsapp_url,
        'mail_label': footer.mail_label,
        'mail_url': footer.mail_url,
        'facebook_label': footer.facebook_label,
        'facebook_url': footer.facebook_url,
        'threads_label': footer.threads_label,
        'threads_url': footer.threads_url,
        'copyright_text': footer.copyright_text,
        'bottom_tagline': footer.bottom_tagline,
        'bottom_link1_label': footer.bottom_link1_label,
        'bottom_link1_url': footer.bottom_link1_url,
        'bottom_link2_label': footer.bottom_link2_label,
        'bottom_link2_url': footer.bottom_link2_url,
    }


def serialize_hero_slide(slide):
    img = _media_path(slide.image)
    return {
        'id': slide.id,
        'title': slide.title,
        'description': slide.description or '',
        'image': img,
        'image_url': img,
        'primary_btn_text': slide.primary_btn_text or '',
        'primary_btn_url': slide.primary_btn_url or '',
        'secondary_btn_text': slide.secondary_btn_text or '',
        'secondary_btn_url': slide.secondary_btn_url or '',
        'display_order': slide.display_order,
        'is_active': slide.is_active,
    }


def serialize_category(cat, include_count=False):
    img = _media_path(cat.image)
    data = {
        'id': cat.id,
        'name': cat.name,
        'slug': cat.slug,
        'icon': cat.icon or '',
        'image': img,
        'image_url': img,
    }
    if include_count:
        data['product_count'] = getattr(cat, 'product_count', cat.products.count())
    return data


def serialize_subproduct(sp):
    img = _media_path(sp.image)
    return {
        'id': sp.id,
        'product_id': sp.product_id,
        'product_name': sp.product.name if sp.product else '',
        'name': sp.name,
        'price': float(sp.price),
        'discount_price': float(sp.discount_price) if sp.discount_price is not None else None,
        'final_price': float(sp.final_price),
        'description': sp.description or '',
        'extra_features': sp.extra_features or '',
        'stock': sp.stock,
        'image': img,
        'image_url': img,
    }


def serialize_item(item):
    img = _media_path(item.image)
    return {
        'id': item.id,
        'name': item.name,
        'slug': item.slug,
        'category_id': item.category_id,
        'category_name': item.category.name if item.category else 'Uncategorized',
        'description': item.description or '',
        'cost_price': float(item.cost_price),
        'final_price': float(item.cost_price),
        'stock': item.stock,
        'image': img,
        'image_url': img,
    }


def serialize_product(prod, include_subproducts=False, include_allowed_items=False):
    price = float(prod.price)
    discount_price = float(prod.discount_price) if prod.discount_price is not None else None
    discount_percent = 0
    if discount_price is not None and price > 0 and discount_price < price:
        discount_percent = round(((price - discount_price) / price) * 100)
    img1 = _media_path(prod.image_1)

    data = {
        'id': prod.id,
        'name': prod.name,
        'slug': prod.slug,
        'category_id': prod.category_id,
        'category_name': prod.category.name if prod.category else '',
        'category_slug': prod.category.slug if prod.category else '',
        'description': prod.description or '',
        'price': price,
        'discount_price': discount_price,
        'final_price': float(prod.final_price),
        'discount_percent': discount_percent,
        'stock': prod.stock,
        'is_available': prod.is_available,
        'is_in_stock': prod.is_in_stock,
        'item_limit': prod.item_limit or 0,
        'is_customizable': prod.is_customizable,
        'is_trending': prod.is_trending,
        'is_new_arrival': prod.is_new_arrival,
        'is_best_seller': prod.is_best_seller,
        'is_personalized': prod.is_personalized,
        'occasion': prod.occasion or '',
        'color': prod.color or '',
        'rating': float(prod.rating or 5.0),
        'video_url': prod.video_url or '',
        'image_1': img1,
        'image_url': img1,
        'image_2': _media_path(prod.image_2),
        'image_3': _media_path(prod.image_3),
    }
    if include_subproducts:
        sps = list(prod.sub_products.all())
        data['sub_products'] = [serialize_subproduct(sp) for sp in sps]
        data['sub_product_count'] = len(sps)
    if include_allowed_items:
        data['allowed_item_ids'] = list(prod.allowed_items.values_list('id', flat=True))
    return data


def serialize_review(rev):
    store_rev = getattr(rev, 'store_review', None)
    return {
        'id': rev.id,
        'product_id': rev.product_id,
        'product_name': rev.product.name if rev.product else '',
        'product_slug': rev.product.slug if rev.product else '',
        'username': rev.user.username if rev.user else 'Customer',
        'rating': rev.rating,
        'comment': rev.comment,
        'created_at': rev.created_at.isoformat() if rev.created_at else '',
        'is_approved': store_rev.is_approved if store_rev else False,
        'manager_reply': store_rev.manager_reply if store_rev else '',
    }


def serialize_cart_item(citem):
    box_items = []
    if citem.is_custom_box:
        for bi in citem.box_items.select_related('product', 'subproduct', 'item').all():
            box_items.append({
                'id': bi.id,
                'name': bi.item_name,
                'unit_price': float(bi.unit_price),
                'quantity': bi.quantity,
                'line_total': float(bi.line_total),
            })

    addons = [
        {'token': f'item-{a.id}', 'id': a.id, 'name': a.name, 'price': float(a.cost_price)}
        for a in citem.addons.all()
    ]
    addon_subproducts = [
        {'token': f'sp-{sp.id}', 'id': sp.id, 'name': sp.name, 'price': float(sp.final_price)}
        for sp in citem.addon_subproducts.all()
    ]

    image_url = ''
    if citem.custom_image:
        image_url = _media_path(citem.custom_image)
    elif citem.subproduct and citem.subproduct.image:
        image_url = _media_path(citem.subproduct.image)
    elif citem.product and citem.product.image_1:
        image_url = _media_path(citem.product.image_1)

    unit_price = 0.0
    if citem.is_custom_box:
        unit_price = float(citem.box_unit_price)
    elif citem.subproduct:
        unit_price = float(citem.subproduct.final_price)
    elif citem.product:
        unit_price = float(citem.product.final_price)

    return {
        'id': citem.id,
        'display_name': citem.display_name,
        'product_id': citem.product_id,
        'product_slug': citem.product.slug if citem.product else '',
        'subproduct_id': citem.subproduct_id,
        'category_name': citem.category.name if citem.category else '',
        'is_custom_box': citem.is_custom_box,
        'is_removed_subproduct': bool(citem.subproduct_id and citem.quantity == 0),
        'quantity': citem.quantity,
        'unit_price': unit_price,
        'total_item_price': float(citem.total_item_price),
        'image': image_url,
        'custom_name': citem.custom_name or '',
        'custom_message': citem.custom_message or '',
        'custom_font': citem.custom_font or '',
        'custom_color': citem.custom_color or '',
        'variant': citem.variant or '',
        'box_items': box_items,
        'addons': addons,
        'addon_subproducts': addon_subproducts,
    }


def serialize_order(order, include_items=False):
    data = {
        'id': order.id,
        'full_name': order.full_name,
        'phone': order.phone,
        'address': order.address,
        'delivery_date': order.delivery_date.isoformat() if order.delivery_date else None,
        'gift_wrap': order.gift_wrap,
        'gift_message': order.gift_message or '',
        'payment_method': order.payment_method,
        'payment_status': order.payment_status,
        'razorpay_order_id': order.razorpay_order_id or '',
        'razorpay_payment_id': order.razorpay_payment_id or '',
        'status': order.status,
        'estimated_delivery': order.estimated_delivery.isoformat() if order.estimated_delivery else None,
        'tracking_number': order.tracking_number or '',
        'delivery_partner': order.delivery_partner or '',
        'total_price': float(order.total_price),
        'points_redeemed': order.points_redeemed,
        'points_discount': float(order.points_discount),
        'created_at': order.created_at.isoformat() if order.created_at else '',
        'user_email': order.user.email if order.user else '',
        'username': order.user.username if order.user else '',
    }
    if include_items:
        items_out = []
        for oi in order.items.select_related('product', 'subproduct', 'category').prefetch_related('box_items').all():
            img = ''
            if oi.custom_image:
                img = _media_path(oi.custom_image)
            elif oi.product and oi.product.image_1:
                img = _media_path(oi.product.image_1)
            items_out.append({
                'id': oi.id,
                'display_name': oi.display_name,
                'product_id': oi.product_id,
                'is_custom_box': oi.is_custom_box,
                'quantity': oi.quantity,
                'price': float(oi.price),
                'total_item_price': float(oi.total_item_price),
                'image': img,
                'variant': oi.variant or '',
                'custom_name': oi.custom_name or '',
                'custom_message': oi.custom_message or '',
                'custom_font': oi.custom_font or '',
                'custom_color': oi.custom_color or '',
                'box_items': [
                    {
                        'name': bi.product_name,
                        'unit_price': float(bi.unit_price),
                        'quantity': bi.quantity,
                        'line_total': float(bi.line_total),
                    }
                    for bi in oi.box_items.all()
                ],
            })
        data['items'] = items_out
    return data


def serialize_user(user):
    if not user or not user.is_authenticated:
        return {
            'authenticated': False,
            'id': None,
            'username': '',
            'first_name': '',
            'last_name': '',
            'email': '',
            'is_staff': False,
            'phone': '',
            'address': '',
            'reward_points': 0,
        }
    profile = getattr(user, 'profile', None)
    return {
        'authenticated': True,
        'id': user.id,
        'username': user.username,
        'first_name': user.first_name or '',
        'last_name': user.last_name or '',
        'email': user.email or '',
        'is_staff': user.is_staff,
        'phone': profile.phone or '' if profile else '',
        'address': profile.address or '' if profile else '',
        'reward_points': profile.reward_points if profile else 0,
    }
