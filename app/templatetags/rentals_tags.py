from decimal import Decimal, InvalidOperation

from django import template
from django.contrib.humanize.templatetags.humanize import intcomma

register = template.Library()


@register.filter
def kes(value):
    """1234567.5 -> 'KES 1,234,568'"""
    try:
        value = Decimal(value or 0)
    except (InvalidOperation, TypeError):
        return value
    sign = '-' if value < 0 else ''
    return f'KES {sign}{intcomma(int(abs(value).quantize(Decimal("1"))))}'


@register.filter
def short_kes(value):
    """Compact price for cards: 85,000 -> '85K', 12,500,000 -> '12.5M'."""
    try:
        value = float(value or 0)
    except (TypeError, ValueError):
        return value
    for size, suffix in ((1_000_000_000, 'B'), (1_000_000, 'M'), (1_000, 'K')):
        if abs(value) >= size:
            num = f'{value / size:.1f}'.rstrip('0').rstrip('.')
            return f'{num}{suffix}'
    return f'{value:.0f}'


@register.simple_tag(takes_context=True)
def query_replace(context, **kwargs):
    """Keep current GET filters while changing one (used for pagination)."""
    params = context['request'].GET.copy()
    for key, val in kwargs.items():
        params[key] = val
    return params.urlencode()


@register.filter
def wa_number(phone):
    """Turn '0722 123 456' / '+254722123456' into '254722123456' for wa.me links."""
    digits = ''.join(ch for ch in str(phone or '') if ch.isdigit())
    if digits.startswith('0'):
        digits = '254' + digits[1:]
    elif len(digits) == 9:
        digits = '254' + digits
    return digits
