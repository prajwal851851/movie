// Recommendations page - AI-powered discovery for a premium experience
import React, { useState, useEffect, useRef } from 'react';
import { useSearchParams } from 'react-router-dom';

import { MovieCard } from '../components/MovieCard';
import { SkeletonGrid } from '../components/LoadingSpinner';

import { apiService } from '../services/api.service';
import { AdBanner } from '../components/AdBanner';
import { InstantSearch } from '../components/InstantSearch';
import type { Movie } from '../types';

export const Recommendations: React.FC = () => {
    const [searchParams, setSearchParams] = useSearchParams();
    const [query, setQuery] = useState(searchParams.get('q') || '');
    const [sourceMovie, setSourceMovie] = useState<Movie | null>(null);
    const [similarMovies, setSimilarMovies] = useState<Movie[]>([]);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [hasSearched, setHasSearched] = useState(false);
    const searchTimeoutRef = useRef<any>(null);

    // Sync query from URL on mount only
    useEffect(() => {
        const urlQuery = searchParams.get('q') || '';
        if (urlQuery && !hasSearched) {
            setQuery(urlQuery);
            performSearch(urlQuery);
        }
    }, []);

    const performSearch = async (searchQuery: string) => {
        if (!searchQuery.trim()) {
            setSourceMovie(null);
            setSimilarMovies([]);
            setError(null);
            setHasSearched(false);
            return;
        }

        setLoading(true);
        setError(null);
        setHasSearched(true);

        try {
            const data = await apiService.getSimilarMovies(searchQuery);
            setSourceMovie(data.source_movie);
            setSimilarMovies(data.similar);

            // Update URL without reloading
            setSearchParams({ q: searchQuery }, { replace: true });
        } catch (err: any) {
            console.error('Recommendations search error:', err);
            if (err.message?.includes('No matching movie found')) {
                setError(`We couldn't find "${searchQuery}" in our library. Try a different title!`);
            } else {
                setError('Something went wrong. Please try again.');
            }
            setSourceMovie(null);
            setSimilarMovies([]);
        } finally {
            setLoading(false);
        }
    };

    const handleSearch = (value: string) => {
        setQuery(value);

        // Clear existing timeout
        if (searchTimeoutRef.current) {
            clearTimeout(searchTimeoutRef.current);
        }

        // Only search if 3+ chars
        if (value.trim().length >= 3) {
            // Set a new timeout to perform search
            searchTimeoutRef.current = setTimeout(() => {
                performSearch(value);
            }, 600); // 600ms debounce for smoother typing
        } else if (value.trim().length === 0 && hasSearched) {
            // Immediate clear if user deletes everything
            performSearch('');
        }
    };

    return (
        <div className="min-h-screen bg-dark-950 text-white selection:bg-primary/30 relative overflow-hidden">
            {/* Mesh Gradient Background */}
            <div className="absolute top-0 left-0 w-full h-[600px] pointer-events-none opacity-20">
                <div className="absolute top-[-10%] left-[-10%] w-[50%] h-[80%] bg-primary/40 blur-[120px] rounded-full animate-pulse-gentle" />
                <div className="absolute bottom-0 right-[-5%] w-[40%] h-[60%] bg-blue-600/30 blur-[100px] rounded-full" />
            </div>

            <div className="relative z-10 max-w-7xl mx-auto px-6 pt-16 pb-32">
                {/* Top-Right Ads */}
                <div className="absolute top-16 right-6 hidden lg:block opacity-60 hover:opacity-100 transition-opacity">
                    <AdBanner spot="a179ab2096c04f398466853e958bd24" desktopSpot="76dd0e57bb1142a28b4018d6f819315a" width="300" height="250" />
                </div>

                {/* Hero Section */}
                <div className="text-center mb-16 animate-fade-in-up relative z-50">
                    <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-white/5 border border-white/10 text-primary text-xs font-black uppercase tracking-widest mb-6">
                        <span className="relative flex h-2 w-2">
                            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-primary opacity-75"></span>
                            <span className="relative inline-flex rounded-full h-2 w-2 bg-primary"></span>
                        </span>
                        AI Powered Recommendations
                    </div>
                    <h1 className="text-5xl md:text-7xl font-black mb-6 tracking-tighter leading-none italic">
                        Find Your Next <span className="text-transparent bg-clip-text bg-gradient-to-r from-primary via-red-500 to-primary animate-gradient-x">Obsession</span>
                    </h1>
                    <p className="text-gray-400 text-lg md:text-xl max-w-2xl mx-auto leading-relaxed">
                        Enter a title you love, and our AI will discover the perfect matches hidden in our library.
                    </p>

                    {/* Centered Search Bar */}
                    <div className="mt-12 max-w-2xl mx-auto relative group">
                        <div className="absolute -inset-1 bg-gradient-to-r from-primary/20 to-red-500/20 rounded-3xl blur opacity-25 group-hover:opacity-100 transition duration-1000 group-hover:duration-200" />
                        <div className="relative glass-dark p-2 rounded-2xl border border-white/10 shadow-2xl flex items-center">
                            <div className="pl-4 text-gray-500">
                                <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
                                </svg>
                            </div>
                            <InstantSearch
                                value={query}
                                onChange={handleSearch}
                                placeholder="Enter a title to find similar matches..."
                                className="w-full !bg-transparent border-none focus:ring-0 text-lg py-4 px-4"
                                onSearch={performSearch}
                                showSuggestions={true}
                                onSelect={(movie) => {
                                    setQuery(movie.title);
                                    performSearch(movie.imdb_id);
                                }}
                            />
                        </div>

                        {/* Suggestions pills */}
                        {!hasSearched && (
                            <div className="mt-6 flex flex-wrap gap-2 justify-center animate-fade-in-up delay-200">
                                {['The Office', 'Stranger Things', 'Breaking Bad', 'The Dark Knight', 'Inception'].map((s) => (
                                    <button
                                        key={s}
                                        onClick={() => {
                                            setQuery(s);
                                            performSearch(s);
                                        }}
                                        className="px-4 py-1.5 rounded-full bg-white/5 hover:bg-white/10 border border-white/5 hover:border-primary/50 text-xs font-bold text-gray-400 hover:text-white transition-all transform hover:scale-105"
                                    >
                                        {s}
                                    </button>
                                ))}
                            </div>
                        )}
                    </div>
                </div>

                {/* Content Area */}

                {/* Content Area */}
                <div className="min-h-[400px]">
                    {loading && (
                        <div className="animate-fade-in">
                            <div className="flex items-center gap-3 mb-8">
                                <div className="h-6 w-32 bg-white/5 rounded-md animate-pulse" />
                            </div>
                            <SkeletonGrid count={12} />
                        </div>
                    )}

                    {!loading && error && (
                        <div className="text-center py-20 bg-white/5 border border-white/10 rounded-[40px] animate-scale-in">
                            <div className="w-24 h-24 bg-red-500/10 text-red-500 rounded-full flex items-center justify-center mx-auto mb-8 text-4xl">
                                ✕
                            </div>
                            <h2 className="text-3xl font-black mb-4">No Match Found</h2>
                            <p className="text-gray-500 max-w-md mx-auto mb-8">{error}</p>
                            <button
                                onClick={() => { setQuery(''); setError(null); setHasSearched(false); setSearchParams({}); }}
                                className="px-8 py-3 bg-white text-dark-950 font-black rounded-full hover:bg-primary hover:text-white transition-all transform active:scale-95"
                            >
                                Try Again
                            </button>
                        </div>
                    )}

                    {!loading && !error && sourceMovie && similarMovies.length > 0 && (
                        <div className="animate-fade-in space-y-20">
                            {/* Source Movie Banner */}
                            <div className="relative group overflow-hidden rounded-[40px] border border-white/10">
                                {/* Blurred Backdrop */}
                                {sourceMovie.poster && (
                                    <div
                                        className="absolute inset-0 z-0 opacity-40 blur-3xl scale-110 pointer-events-none"
                                        style={{ backgroundImage: `url(https://image.tmdb.org/t/p/original/${sourceMovie.poster})`, backgroundSize: 'cover' }}
                                    />
                                )}
                                <div className="absolute inset-0 bg-gradient-to-r from-dark-950 via-dark-950/60 to-transparent z-10" />

                                <div className="relative z-20 p-8 md:p-12 flex flex-col md:flex-row items-center gap-10">
                                    <div className="relative">
                                        <div className="absolute -inset-4 bg-primary/20 blur-2xl rounded-full opacity-0 group-hover:opacity-100 transition-opacity duration-700" />
                                        <img
                                            src={sourceMovie.poster ? `https://image.tmdb.org/t/p/w500/${sourceMovie.poster}` : ''}
                                            alt={sourceMovie.title}
                                            className="w-40 h-60 md:w-48 md:h-72 object-cover rounded-2xl shadow-[0_32px_64px_-16px_rgba(0,0,0,0.5)] transform group-hover:scale-105 transition-transform duration-700 border border-white/10"
                                        />
                                    </div>
                                    <div className="text-center md:text-left">
                                        <p className="text-primary font-black uppercase tracking-[0.3em] text-[10px] mb-4">Recommendations for fans of</p>
                                        <h2 className="text-4xl md:text-6xl font-black tracking-tighter mb-4 italic">
                                            {sourceMovie.title}
                                            <span className="text-gray-500 font-normal ml-3">({sourceMovie.year})</span>
                                        </h2>
                                        <div className="flex flex-wrap justify-center md:justify-start gap-3 mt-6">
                                            <span className="px-3 py-1 rounded-md bg-white/10 text-xs font-bold border border-white/10 capitalize">{sourceMovie.content_type}</span>
                                            {sourceMovie.imdb_rating && (
                                                <span className="px-3 py-1 rounded-md bg-yellow-500/20 text-yellow-500 text-xs font-black border border-yellow-500/20 italic">★ {sourceMovie.imdb_rating}</span>
                                            )}
                                        </div>
                                    </div>
                                </div>
                            </div>

                            {/* Recommendations Grid */}
                            <div>
                                <div className="flex items-end justify-between mb-10 border-b border-white/5 pb-6">
                                    <div>
                                        <h3 className="text-2xl font-black uppercase tracking-tighter italic">Recommended by Content Similarity</h3>
                                        <p className="text-gray-500 text-sm mt-1">Showing {similarMovies.length} hand-picked matches for {sourceMovie.title}</p>
                                    </div>
                                    <div className="hidden md:flex gap-2">
                                        <div className="w-10 h-1 bg-primary rounded-full" />
                                        <div className="w-2 h-1 bg-white/10 rounded-full" />
                                        <div className="w-2 h-1 bg-white/10 rounded-full" />
                                    </div>
                                </div>
                                <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6 gap-x-6 gap-y-12">
                                    {similarMovies.map((movie, index) => (
                                        <div key={`${movie.imdb_id}-${index}`} className="animate-fade-in-up" style={{ animationDelay: `${index * 50}ms` }}>
                                            <MovieCard movie={movie} />
                                        </div>
                                    ))}
                                </div>
                            </div>
                        </div>
                    )}

                    {!loading && !error && !hasSearched && (
                        <div className="grid grid-cols-1 md:grid-cols-3 gap-8 mt-12 opacity-80">
                            {[
                                { icon: '', title: 'Smart Search', desc: 'Predictive matches for every title' },
                                { icon: '', title: 'Instant Data', desc: 'Matched against your library' },
                                { icon: '', title: 'Watch Directly', desc: 'No more searching for links' }
                            ].map((feature, i) => (
                                <div key={i} className="glass-dark border border-white/5 p-8 rounded-[32px] hover:bg-white/5 transition-colors">
                                    <div className="text-4xl mb-4">{feature.icon}</div>
                                    <h3 className="text-lg font-bold mb-2">{feature.title}</h3>
                                    <p className="text-gray-500 text-sm leading-relaxed">{feature.desc}</p>
                                </div>
                            ))}
                        </div>
                    )}
                </div>
            </div>

            <style dangerouslySetInnerHTML={{
                __html: `
                @keyframes gradient-x {
                    0%, 100% { background-position: 0% 50%; }
                    50% { background-position: 100% 50%; }
                }
                .animate-gradient-x {
                    background-size: 200% 100%;
                    animation: gradient-x 3s linear infinite;
                }
                .animate-fade-in-up {
                    animation: fadeInUp 0.8s ease-out forwards;
                }
                @keyframes fadeInUp {
                    from { opacity: 0; transform: translateY(30px); }
                    to { opacity: 1; transform: translateY(0); }
                }
                .delay-200 { animation-delay: 200ms; }
                .glass-dark {
                    background: rgba(10, 10, 10, 0.4);
                    backdrop-filter: blur(20px) saturate(180%);
                    -webkit-backdrop-filter: blur(20px) saturate(180%);
                }
            `}} />
        </div>
    );
};
