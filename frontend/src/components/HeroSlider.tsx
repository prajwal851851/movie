import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import type { Movie } from '../types';
import { useApp } from '../context/AppContext';
import { apiService } from '../services/api.service';

interface HeroSliderProps {
    movies: Movie[];
}

export const HeroSlider: React.FC<HeroSliderProps> = ({ movies }) => {
    const [currentIndex, setCurrentIndex] = useState(0);
    const navigate = useNavigate();
    const { toggleFavorite, isFavorite, addToList, isInList } = useApp();

    const nextSlide = useCallback(() => {
        setCurrentIndex((prev) => (prev + 1) % movies.length);
    }, [movies.length]);

    useEffect(() => {
        const interval = setInterval(() => {
            nextSlide();
        }, 10000); // 10 seconds per slide

        return () => clearInterval(interval);
    }, [nextSlide]);

    if (!movies.length) return null;

    const currentMovie = movies[currentIndex];

    // Preload next image and fetch missing ratings
    const [sliderRatings, setSliderRatings] = useState<Record<string, number>>({});

    useEffect(() => {
        const nextIndex = (currentIndex + 1) % movies.length;
        const img = new Image();
        if (movies[nextIndex]?.poster_url) {
            img.src = movies[nextIndex].poster_url;
        }

        // Fetch missing ratings for all movies in slider with staggered delay
        movies.forEach((movie, index) => {
            if (!movie.imdb_id) return; // Guard clause
            // Fetch if rating is null/undefined/0. Skip if -1 (negative cache)
            if ((movie.imdb_rating === undefined || movie.imdb_rating === null || movie.imdb_rating === 0) && !sliderRatings[movie.imdb_id]) {
                const delay = index * 500 + Math.random() * 3000;
                setTimeout(() => {
                    apiService.getImdbRating(movie.imdb_id).then((data: { imdb_rating: number | null }) => {
                        if (data && data.imdb_rating) {
                            setSliderRatings(prev => ({ ...prev, [movie.imdb_id]: data.imdb_rating! }));
                        }
                    }).catch(() => { /* Silent fail */ });
                }, delay);
            }
        });
    }, [movies, sliderRatings]);

    const handlePlay = (e: React.MouseEvent) => {
        e.stopPropagation();
        navigate(`/watch/${currentMovie.imdb_id}`);
    };

    return (
        <div className="relative h-[70vh] md:h-[80vh] w-full overflow-hidden group bg-dark-900">
            {/* Background Images */}
            {movies.map((movie, index) => (
                <div
                    key={movie.imdb_id}
                    className={`absolute inset-0 transition-opacity duration-1000 ease-in-out ${index === currentIndex ? 'opacity-100 z-10' : 'opacity-0 z-0'
                        }`}
                >
                    {movie.poster_url ? (
                        <img
                            src={movie.poster_url.replace('/w500/', '/w1280/')}
                            alt={movie.title}
                            className="w-full h-full object-cover object-center"
                        />
                    ) : (
                        <div className="w-full h-full bg-dark-800" />
                    )}
                    {/* Gradient Overlays (Matching FeaturedMovieHero) */}
                    <div className="absolute inset-0 bg-gradient-to-t from-dark-900 via-dark-900/60 to-transparent" />
                    <div className="absolute inset-0 bg-gradient-to-r from-dark-900 via-dark-900/40 to-transparent" />
                </div>
            ))}

            {/* Content */}
            <div className="relative z-20 h-full max-w-7xl mx-auto px-6 md:px-12 lg:px-16 flex flex-col justify-end pb-32 md:pb-40">
                {/* Outline Rank Number in Background */}
                <div className="absolute left-[35%] md:left-[40%] top-[25%] md:top-[15%] pointer-events-none select-none opacity-10 z-0">
                    <span className="text-[18rem] md:text-[28rem] font-black text-transparent leading-none" style={{ WebkitTextStroke: '6px rgba(255,255,255,1)' }}>
                        #{currentIndex + 1}
                    </span>
                </div>

                <div className="max-w-3xl space-y-4 animate-fade-in-up z-10">
                    {/* Title */}
                    <h1 className="text-5xl md:text-7xl font-black text-white leading-tight drop-shadow-2xl break-words max-w-full">
                        {currentMovie.title}
                    </h1>

                    {/* Clean Subtitle Description */}
                    <p className="text-white/90 text-lg md:text-xl font-medium tracking-wide drop-shadow-md">
                        Watch {currentMovie.title} online free in HD on StreamMux.
                    </p>

                    {/* Action Button */}
                    <div className="pt-4">
                        <button
                            onClick={handlePlay}
                            className="bg-white text-black px-8 py-3 rounded-md text-base md:text-lg font-bold flex items-center gap-2 hover:bg-white/95 transition-all shadow-xl hover:scale-105 active:scale-95"
                        >
                            <svg className="w-5 h-5 fill-current" viewBox="0 0 24 24">
                                <path d="M8 5v14l11-7z" />
                            </svg>
                            Watch Now
                        </button>
                    </div>
                </div>
            </div>
        </div>
    );
};
