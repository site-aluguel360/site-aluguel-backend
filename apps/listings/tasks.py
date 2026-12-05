import logging

from django.utils import timezone

logger = logging.getLogger(__name__)


def calculate_quality_score_task(listing_id):
    from .models import Listing
    listing = Listing.objects.get(pk=listing_id)
    listing.quality_score = listing.calculate_quality_score()
    listing.save(update_fields=['quality_score'])
    return listing.quality_score


def expire_old_listings():
    from .models import Listing, ListingStatus
    return Listing.objects.filter(status=ListingStatus.PUBLICADO, expires_at__lt=timezone.now()).update(status=ListingStatus.EXPIRADO)


def recalculate_all_quality_scores():
    from .models import Listing
    for listing_id in Listing.objects.exclude(status='EXPIRADO').values_list('id', flat=True):
        calculate_quality_score_task(str(listing_id))
