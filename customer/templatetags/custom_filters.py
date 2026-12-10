from django import template
from datetime import date

register = template.Library()

@register.filter
def subtract(value, arg):
    try:
        return float(value) - float(arg)
    except (ValueError, TypeError):
        return 0

@register.filter
def days_until(value):
    if not value:
        return 0
    today = date.today()
    # Check if value is datetime.date or datetime.datetime
    if hasattr(value, 'date'):
        target_date = value.date()
    else:
        target_date = value
    delta = target_date - today
    return delta.days

