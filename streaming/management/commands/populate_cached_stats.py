from django.core.management.base import BaseCommand
from django.db.models import Avg, Count, Q
from django.utils import timezone
from streaming.models import Movie, MovieInteraction, Review
from django.db import transaction


class Command(BaseCommand):
    help = 'Populate cached aggregation fields for all movies (optimized batch version)'

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('Starting to populate cached fields (batch mode)...'))
        
        movies = Movie.objects.all()
        total = movies.count()
        updated = 0
        
        # Process in batches for better performance
        batch_size = 500
        
        for i in range(0, total, batch_size):
            batch_movies = movies[i:i + batch_size]
            
            with transaction.atomic():
                for movie in batch_movies:
                    # Calculate likes
                    likes_count = MovieInteraction.objects.filter(
                        movie=movie,
                        interaction_type='like'
                    ).count()
                    
                    # Calculate dislikes  
                    dislikes_count = MovieInteraction.objects.filter(
                        movie=movie,
                        interaction_type='dislike'
                    ).count()
                    
                    # Calculate average rating
                    avg_rating = Review.objects.filter(movie=movie).aggregate(
                        avg=Avg('rating')
                    )['avg']
                    
                    # Update the movie
                    movie.cached_likes_count = likes_count
                    movie.cached_dislikes_count = dislikes_count
                    movie.cached_average_rating = avg_rating
                    movie.cached_stats_updated = timezone.now()
                    movie.save(update_fields=[
                        'cached_likes_count',
                        'cached_dislikes_count', 
                        'cached_average_rating',
                        'cached_stats_updated'
                    ])
                    
                    updated += 1
            
            self.stdout.write(f'Processed {min(i + batch_size, total)}/{total} movies...')
        
        self.stdout.write(
            self.style.SUCCESS(f'Successfully updated {updated} movies!')
        )
