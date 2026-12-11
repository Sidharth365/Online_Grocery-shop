"""Template filters used across the storefront."""
from decimal import Decimal, InvalidOperation

from django import template

register = template.Library()


@register.filter
def inr(value):
    """Format a number with Indian digit grouping, e.g. 1234567 -> 12,34,567."""
    try:
        amount = Decimal(str(value or 0))
    except (InvalidOperation, ValueError, TypeError):
        return value
    negative = amount < 0
    amount = abs(amount).quantize(Decimal("0.01"))
    whole, fraction = f"{amount:.2f}".split(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        whole = ",".join(groups + [tail])
    return f"{'-' if negative else ''}{whole}.{fraction}"


@register.filter
def get_item(mapping, key):
    if hasattr(mapping, "get"):
        return mapping.get(key)
    return None


@register.filter
def star_range(value):
    try:
        return range(int(round(float(value or 0))))
    except (TypeError, ValueError):
        return range(0)


@register.filter
def percent_of(value, total):
    try:
        value, total = float(value or 0), float(total or 0)
        return round(value / total * 100) if total else 0
    except (TypeError, ValueError):
        return 0
