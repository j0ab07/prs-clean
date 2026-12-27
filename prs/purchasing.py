# Purchase rules: limits, allowed days and stock.
# Call these inside a transaction: the row locks stop two sales at once from
# both passing the same check.

from datetime import timedelta

from django.db.models import Sum
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import Individual, MerchantStock, Purchase


def _check_limit(person, item, quantity, when, ignore=None):
    """Refuse the sale if it takes the person over the item's daily or weekly limit."""
    Individual.objects.select_for_update().get(pk=person.pk)

    if item.limit_period == 'daily':
        start = when.replace(hour=0, minute=0, second=0, microsecond=0)
        end = start + timedelta(days=1)
    else:
        # Rolling week. The later half only matters when an old sale is edited.
        start, end = when - timedelta(days=7), when + timedelta(days=7)

    bought = Purchase.objects.filter(
        prs_id=person, item=item, purchase_date__gte=start, purchase_date__lt=end)
    if ignore:
        bought = bought.exclude(pk=ignore.pk)
    total = bought.aggregate(total=Sum('quantity'))['total'] or 0

    if total + quantity > item.purchase_limit:
        raise ValidationError({'detail': (
            f'Purchase limit exceeded: {item.purchase_limit} {item.name} {item.limit_period}, '
            f'{total} already bought.')})


def _change_stock(merchant, item, change):
    """Add to (or, if negative, take from) a merchant's stock of an item."""
    stock = MerchantStock.objects.select_for_update().filter(merchant=merchant, item=item).first()
    if stock is None:
        if change < 0:
            raise ValidationError({'detail': 'This merchant does not stock that item.'})
        return  # The merchant stopped stocking it, so there is nothing to top up
    if stock.stock_level + change < 0:
        raise ValidationError({'detail': f'Only {stock.stock_level} left in stock.'})
    stock.stock_level += change
    stock.save()


def record_sale(person, merchant, item, quantity):
    """Check every rule for a new sale, then take the goods out of stock."""
    now = timezone.now()
    if item.allowed_purchase_day and now.strftime('%A') != item.allowed_purchase_day:
        raise ValidationError({'detail': f'{item.name} can only be bought on {item.allowed_purchase_day}.'})
    _check_limit(person, item, quantity, now)
    _change_stock(merchant, item, -quantity)


def change_sale(purchase, new_quantity):
    """Correct the quantity of an existing sale."""
    extra = new_quantity - purchase.quantity
    if extra > 0:
        _check_limit(purchase.prs_id, purchase.item, new_quantity, purchase.purchase_date, ignore=purchase)
    if extra:
        _change_stock(purchase.merchant, purchase.item, -extra)


def cancel_sale(purchase):
    """Put the goods from a deleted sale back into stock."""
    _change_stock(purchase.merchant, purchase.item, purchase.quantity)
