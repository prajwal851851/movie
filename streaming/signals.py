# streaming/signals.py
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from django.db.models import Avg, Count, Q
from django.utils import timezone
from .models import MovieInteraction, Review, Movie


@receiver([post_save, post_delete], sender=MovieInteraction)
def update_movie_interaction_cache(sender, instance, **kwargs):
    """Update cached like/dislike counts when interactions change"""
    movie = instance.movie
    
    # Calculate fresh counts
    likes_count = MovieInteraction.objects.filter(
        movie=movie, 
        interaction_type='like'
    ).count()
    
    dislikes_count = MovieInteraction.objects.filter(
        movie=movie,
        interaction_type='dislike'
    ).count()
    
    # Update cached fields
    Movie.objects.filter(pk=movie.pk).update(
        cached_likes_count=likes_count,
        cached_dislikes_count=dislikes_count,
        cached_stats_updated=timezone.now()
    )


@receiver([post_save, post_delete], sender=Review)
def update_movie_rating_cache(sender, instance, **kwargs):
    """Update cached average rating when reviews change"""
    movie = instance.movie
    
    # Calculate fresh average
    avg_rating = Review.objects.filter(movie=movie).aggregate(
        avg=Avg('rating')
    )['avg']
    
    # Update cached field
    Movie.objects.filter(pk=movie.pk).update(
        cached_average_rating=avg_rating,
        cached_stats_updated=timezone.now()
    )

from .models import StreamingLink

@receiver([post_save, post_delete], sender=StreamingLink)
def update_movie_active_links_status(sender, instance, **kwargs):
    """
    Update the has_active_links status on the parent Movie whenever a link changes.
    This enables fast global filtering without distinct/joins.
    """
    movie = instance.movie
    
    # Check if ANY active link exists for this movie
    has_active = StreamingLink.objects.filter(movie=movie, is_active=True).exists()
    
    # Update field ONLY if it's different to minimize writes
    if movie.has_active_links != has_active:
        movie.has_active_links = has_active
        movie.save(update_fields=['has_active_links'])

