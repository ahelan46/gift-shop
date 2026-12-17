from .models import Cart, FooterSettings

def cart_count(request):
    try:
        if request.user.is_authenticated:
            cart = Cart.objects.filter(user=request.user).first()
        else:
            session_id = request.session.session_key
            if session_id:
                cart = Cart.objects.filter(session_id=session_id).first()
            else:
                cart = None
                
        if cart:
            count = sum(item.quantity for item in cart.items.all())
            return {'cart_count': count}
    except Exception:
        pass
    return {'cart_count': 0}


def footer_settings(request):
    try:
        return {'footer': FooterSettings.get_solo()}
    except Exception:
        return {'footer': None}
