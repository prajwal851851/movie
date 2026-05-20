import React, { useState, useEffect } from 'react';
import { MovieCard } from '../components/MovieCard';
import { SkeletonGrid } from '../components/LoadingSpinner';
import { apiService } from '../services/api.service';
import { SEOMeta } from '../components/SEOMeta';
import type { Movie } from '../types';

const ITEMS_PER_PAGE = 24;

export const NepaliMovies: React.FC = () => {
    const [movies, setMovies] = useState<Movie[]>([]);
    const [loading, setLoading] = useState(true);
    const [loadingMore, setLoadingMore] = useState(false);
    const [nextCursor, setNextCursor] = useState<string | null>(null);
    const [hasMore, setHasMore] = useState(true);

    // Initial Load
    useEffect(() => {
        loadMovies(true);
    }, []);

    const loadMovies = async (isReset: boolean = false) => {
        if (isReset) {
            setLoading(true);
        } else {
            setLoadingMore(true);
        }

        try {
            // We fetch specifically for Nepali genre
            const data = await apiService.getMovies({
                genre: 'Nepali',
                cursor: isReset ? undefined : nextCursor || undefined,
                ordering: '-year,-imdb_id'
            });

            if (isReset) {
                setMovies(data.results);
            } else {
                setMovies(prev => [...prev, ...data.results]);
            }

            if (data.next) {
                const url = new URL(data.next, window.location.origin);
                setNextCursor(url.searchParams.get('cursor'));
                setHasMore(true);
            } else {
                setNextCursor(null);
                setHasMore(false);
            }
        } catch (err) {
            console.error('Error loading Nepali movies:', err);
        } finally {
            setLoading(false);
            setLoadingMore(false);
        }
    };

    const loadMore = () => {
        if (loadingMore || !hasMore || !nextCursor) return;
        loadMovies();
    };

    // Infinite Scroll detection
    useEffect(() => {
        const handleScroll = () => {
            if (window.innerHeight + document.documentElement.scrollTop < document.documentElement.offsetHeight - 800 || loadingMore || !hasMore) return;
            loadMore();
        };

        window.addEventListener('scroll', handleScroll);
        return () => window.removeEventListener('scroll', handleScroll);
    }, [loadingMore, hasMore, nextCursor]);

    return (
        <div className="min-h-screen bg-dark-900 pb-20">
            <SEOMeta
                title="Nepali Movies - StreamMux"
                description="Watch full-length Nepali movies for free on StreamMux. High quality HD streaming, no registration required."
                keywords="watch nepali movies online, free nepali movies, full nepali films, streammux nepali"
                canonicalUrl="https://streammux.digital/nepali"
            />

            {/* Header section with Nepali flag / accent */}
            <div className="pt-24 pb-12 px-6 md:px-12 bg-gradient-to-b from-primary/10 to-transparent">
                <div className="max-w-7xl mx-auto flex flex-col md:flex-row md:items-center justify-between gap-6">
                    <div>
                        <div className="flex items-center gap-3 mb-2">
                            <span className="text-4xl">🇳🇵</span>
                            <h1 className="text-4xl md:text-5xl font-black text-white uppercase tracking-tighter">
                                Nepali <span className="text-primary">Movies</span>
                            </h1>
                        </div>
                        <p className="text-dark-300 text-lg max-w-2xl font-medium">
                            Explore the best of Nepali cinema. From latest blockbusters to evergreen classics, watch them all in HD quality for free.
                        </p>
                    </div>
                </div>
            </div>

            {/* Content Grid */}
            <div className="px-6 md:px-12 space-y-8">
                {loading ? (
                    <SkeletonGrid count={ITEMS_PER_PAGE} />
                ) : (
                    <>
                        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6 gap-x-4 gap-y-10 animate-fade-in">
                            {movies.map((movie, index) => (
                                <MovieCard key={`${movie.imdb_id}-${index}`} movie={movie} />
                            ))}
                        </div>

                        {movies.length === 0 && (
                            <div className="text-center py-24 bg-white/5 rounded-3xl border border-white/5">
                                <div className="text-6xl mb-4">🎥</div>
                                <p className="text-gray-400 text-xl font-bold">No Nepali movies found yet.</p>
                                <p className="text-gray-600 mt-2">Our crawlers are working hard to bring them to you!</p>
                            </div>
                        )}

                        {/* Infinite Scroll Loader & End Message */}
                        <div className="mt-16 flex flex-col items-center justify-center py-10 border-t border-white/5">
                            {loadingMore && (
                                <div className="flex items-center gap-3 text-gray-400">
                                    <div className="w-8 h-8 border-3 border-primary border-t-transparent rounded-full animate-spin"></div>
                                    <span className="font-black tracking-widest text-xs uppercase">Discovering More...</span>
                                </div>
                            )}

                            {!hasMore && movies.length > 0 && (
                                <div className="text-center space-y-2 py-4">
                                    <p className="text-gray-500 text-sm font-bold tracking-widest uppercase opacity-40">
                                        You've reached the end of our Nepali collection
                                    </p>
                                    <div className="w-12 h-1 bg-primary/20 mx-auto rounded-full"></div>
                                </div>
                            )}
                        </div>
                    </>
                )}
            </div>
        </div>
    );
};
