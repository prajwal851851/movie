import React, { useState, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import { MovieCard } from '../components/MovieCard';
import { SkeletonGrid, SkeletonCarousel } from '../components/LoadingSpinner';
import { apiService } from '../services/api.service';
import { MovieCarousel } from '../components/MovieCarousel';
import { FeaturedMovieHero } from '../components/FeaturedMovieHero';
import { FilterDropdown } from '../components/FilterDropdown';
import { InstantSearch } from '../components/InstantSearch';
import { useAuth } from '../context/AuthContext';
import { useApp } from '../context/AppContext';
import type { Movie } from '../types';

const ITEMS_PER_PAGE = 54;

export const TvShows: React.FC = () => {
    const { isAuthenticated } = useAuth();
    const { watchHistory, favorites, pageCache, setPageCacheData } = useApp();

    const [series, setSeries] = useState<Movie[]>(pageCache['series']?.series || []);
    const [featuredSeries, setFeaturedSeries] = useState<Movie | null>(pageCache['series']?.featuredSeries || null);
    const [loading, setLoading] = useState(!pageCache['series']);
    const [loadingMore, setLoadingMore] = useState(false);
    const [currentPage, setCurrentPage] = useState(1);
    const [hasMore, setHasMore] = useState(true);
    const [searchOpen, setSearchOpen] = useState(false);

    const [searchQuery, setSearchQuery] = useState('');
    const [recommendedSeries, setRecommendedSeries] = useState<Movie[]>([]);
    const [genreFilter, setGenreFilter] = useState('');
    const [genres, setGenres] = useState<string[]>([]);
    const [yearFilter, setYearFilter] = useState('');
    const [years, setYears] = useState<number[]>([]);
    const [localSearchQuery, setLocalSearchQuery] = useState('');
    const [recsLoading, setRecsLoading] = useState(false);

    const [searchParams, setSearchParams] = useSearchParams();

    const MAX_ITEMS = 150;

    // Initial Sync from URL + Cache Restoration
    useEffect(() => {
        const urlGenre = searchParams.get('genre') || '';
        const urlSearch = searchParams.get('search') || searchParams.get('q') || '';
        const urlYear = searchParams.get('year') || '';

        // Restore from cache if it's the initial empty state
        if (!urlGenre && !urlSearch && !urlYear && pageCache['series']) {
            const cached = pageCache['series'];
            setSeries(cached.series);
            setFeaturedSeries(cached.featuredSeries);
            setLoading(false);
        }

        setGenreFilter(urlGenre);
        setSearchQuery(urlSearch);
        setLocalSearchQuery(urlSearch);
        setYearFilter(urlYear);

        setSeries(prev => (!urlGenre && !urlSearch && !urlYear && pageCache['series']) ? prev : []);
        setCurrentPage(1);
        setHasMore(true);
        loadSeries(1, true, { genre: urlGenre, search: urlSearch, year: urlYear });
    }, [searchParams]);

    // Initial Load & Genres
    useEffect(() => {
        const init = async () => {
            await Promise.all([loadGenres(), loadYears()]);
        };
        init();
    }, []);

    // Reactive Recommendations
    useEffect(() => {
        loadRecommendations();
    }, [isAuthenticated, watchHistory.length, favorites.length]);

    const loadRecommendations = async () => {
        try {
            setRecsLoading(true);
            const data = await apiService.getRecommendations('series');
            setRecommendedSeries(data);
        } catch (error) {
            console.error('Error loading series recommendations:', error);
        } finally {
            setRecsLoading(false);
        }
    };

    // Filter Changes (Debounced)
    useEffect(() => {
        if (loading && !searchParams.get('genre') && !searchParams.get('search') && !searchParams.get('q')) return;

        const timeout = setTimeout(() => {
            const newParams: Record<string, string> = {};
            if (searchQuery) newParams.search = searchQuery;
            if (genreFilter) newParams.genre = genreFilter;
            if (yearFilter) newParams.year = yearFilter;

            const currentParams = Object.fromEntries(searchParams.entries());
            const hasChanged =
                (newParams.search || '') !== (currentParams.search || currentParams.q || '') ||
                (newParams.genre || '') !== (currentParams.genre || '') ||
                (newParams.year || '') !== (currentParams.year || '');

            if (hasChanged) {
                setSearchParams(newParams, { replace: true });
            }
        }, 500);
        return () => clearTimeout(timeout);
    }, [searchQuery, genreFilter, yearFilter, setSearchParams]);

    const loadGenres = async () => {
        try {
            const genresData = await apiService.getGenres();
            const filteredGenres = genresData.filter(g =>
                !["Thriller", "TV Movie", "Science Fiction", "Horror"].includes(g)
            );
            setGenres(filteredGenres);
        } catch (error) {
            console.error('Error loading genres:', error);
        }
    };

    const loadYears = async () => {
        try {
            const yearsData = await apiService.getYears();
            setYears(yearsData);
        } catch (error) {
            console.error('Error loading years:', error);
        }
    };

    const loadSeries = async (page: number, isReset: boolean = false, overrides?: { search?: string, genre?: string, year?: string }) => {
        const currentSearch = overrides?.search !== undefined ? overrides.search : searchQuery;
        const currentGenre = overrides?.genre !== undefined ? overrides.genre : genreFilter;
        const currentYear = overrides?.year !== undefined ? overrides.year : yearFilter;

        if (isReset) {
            if (!currentSearch && !currentGenre && !currentYear && pageCache['series']) {
                // Skip loading flash if cached
            } else {
                setLoading(true);
            }
        } else {
            setLoadingMore(true);
        }

        try {
            const offset = (page - 1) * ITEMS_PER_PAGE;

            if (offset >= MAX_ITEMS) {
                setHasMore(false);
                return;
            }

            let data;
            if (page === 1 && !currentSearch) {
                // Initial Smart Discovery Grid (Prioritizes History/Favorites + TMDB Hits)
                const discovery = await apiService.getDiscover(
                    'trending',
                    'series',
                    undefined,
                    undefined,
                    currentYear || undefined,
                    currentGenre || undefined
                );
                data = { results: discovery, count: discovery.length };
            } else {
                data = await apiService.getMovies({
                    content_type: 'series',
                    limit: ITEMS_PER_PAGE,
                    offset: offset,
                    search: currentSearch || undefined,
                    genre: currentGenre || undefined,
                    year: currentYear ? parseInt(currentYear) : undefined,
                    year_min: (currentSearch || currentGenre || currentYear) ? undefined : 2011,
                    ordering: (currentSearch || currentGenre || currentYear) ? '-year,-imdb_id' : '-popularity'
                });
            }

            let newFeaturedSeries = featuredSeries;
            if (isReset) {
                setSeries(data.results);
                if (data.results.length > 0) {
                    newFeaturedSeries = data.results[Math.floor(Math.random() * Math.min(data.results.length, 10))];
                    setFeaturedSeries(newFeaturedSeries);
                }
            } else {
                setSeries(prev => [...prev, ...data.results]);
            }

            // Cache discovery results
            if (page === 1 && !currentSearch && !currentGenre && !currentYear) {
                setPageCacheData('series', {
                    series: data.results,
                    featuredSeries: newFeaturedSeries
                });
            }

            const nextOffset = offset + data.results.length;
            setHasMore(data.results.length === ITEMS_PER_PAGE && nextOffset < MAX_ITEMS);
            setCurrentPage(page);
        } catch (err) {
            console.error('Error loading series:', err);
        } finally {
            setLoading(false);
            setLoadingMore(false);
        }
    };

    const loadMore = () => {
        if (loadingMore || !hasMore) return;
        loadSeries(currentPage + 1);
    };

    useEffect(() => {
        const handleScroll = () => {
            if (window.innerHeight + document.documentElement.scrollTop < document.documentElement.offsetHeight - 800 || loadingMore || !hasMore) return;
            loadMore();
        };

        window.addEventListener('scroll', handleScroll);
        return () => window.removeEventListener('scroll', handleScroll);
    }, [loadingMore, hasMore, currentPage]);

    return (
        <div className="min-h-screen bg-dark-900 pb-20">
            {/* Hero Section */}
            {!searchQuery && !genreFilter && !yearFilter && featuredSeries && <FeaturedMovieHero movie={featuredSeries} />}

            {/* Filter Bar */}
            <div className="sticky top-[104px] md:top-[72px] z-40 px-6 py-4 flex flex-wrap items-center justify-between gap-4 bg-dark-900/95 backdrop-blur-md border-b border-white/5 shadow-lg transition-all duration-300">
                <div className="flex items-baseline gap-4">
                    <h2 className="text-2xl font-bold text-white">TV Shows</h2>

                    <FilterDropdown
                        label="All Genres"
                        value={genreFilter}
                        options={genres}
                        onChange={(val) => {
                            setGenreFilter(val);
                        }}
                    />

                    <FilterDropdown
                        label="All Years"
                        value={yearFilter}
                        options={years.map(String)}
                        onChange={(val) => {
                            setYearFilter(val);
                        }}
                    />
                </div>

                <div className="flex items-center gap-4">

                    <div className="relative flex items-center">
                        {searchOpen ? (
                            <div className="flex items-center gap-2 animate-fade-in">
                                <InstantSearch
                                    value={localSearchQuery}
                                    onChange={setLocalSearchQuery}
                                    onSearch={(val) => {
                                        setSearchQuery(val);
                                    }}
                                    placeholder="Search series..."
                                    className="w-48 sm:w-64"
                                    contentType="series"
                                    autoFocus
                                />
                                <button
                                    onClick={() => {
                                        setSearchOpen(false);
                                        setLocalSearchQuery('');
                                        setSearchQuery('');
                                    }}
                                    className="text-gray-400 hover:text-white transition-colors p-1"
                                >
                                    ✕
                                </button>
                            </div>
                        ) : (
                            <button
                                onClick={() => setSearchOpen(true)}
                                className="p-2 text-gray-400 hover:text-white transition-all hover:scale-110"
                                aria-label="Open Search"
                            >
                                <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
                                </svg>
                            </button>
                        )}
                    </div>
                </div>
            </div>

            {/* Content Grid */}
            <div className={`px-6 md:px-12 space-y-8 ${!searchQuery && !genreFilter && !yearFilter ? 'mt-4' : 'pt-10'}`}>
                {/* Recommended Carousel */}
                {!searchQuery && !genreFilter && !yearFilter && (
                    <div className="-mx-6 md:-mx-12">
                        {recsLoading ? (
                            <SkeletonCarousel title={true} />
                        ) : recommendedSeries.length > 0 ? (
                            <MovieCarousel
                                title={isAuthenticated ? "✨ Recommended for You" : "🔥 Popular Picks"}
                                movies={recommendedSeries}
                            />
                        ) : null}
                    </div>
                )}

                {/* Main Grid Header */}
                <div className="flex items-center justify-between border-b border-white/10 pb-2">
                    <h3 className="text-xl font-semibold text-gray-200 uppercase tracking-wider">
                        {searchQuery || genreFilter || yearFilter ? 'Search Results' : 'Explore All TV Shows'}
                    </h3>
                </div>

                {loading ? (
                    <SkeletonGrid count={ITEMS_PER_PAGE} />
                ) : (
                    <>
                        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6 gap-x-4 gap-y-10 animate-fade-in">
                            {series.map((show, index) => (
                                <MovieCard key={`${show.imdb_id}-${index}`} movie={show} />
                            ))}
                        </div>

                        {series.length === 0 && (
                            <div className="text-center py-20">
                                <p className="text-gray-400 text-xl font-medium">No titles found.</p>
                                <p className="text-gray-600 mt-2">Try adjusting your filters.</p>
                            </div>
                        )}

                        {/* Loader & Message */}
                        <div className="mt-16 flex flex-col items-center justify-center py-10 border-t border-white/5">
                            {loadingMore && (
                                <div className="flex items-center gap-3 text-gray-400">
                                    <div className="w-6 h-6 border-2 border-primary border-t-transparent rounded-full animate-spin"></div>
                                    <span className="font-bold tracking-widest text-xs uppercase">Loading More...</span>
                                </div>
                            )}

                            {!hasMore && series.length > 0 && (
                                <div className="text-center space-y-2 py-4">
                                    <p className="text-gray-500 text-sm font-medium tracking-widest uppercase opacity-50">
                                        End of content. Loading more content may slow down the website; please use the search bar to find your favorite content.
                                    </p>
                                </div>
                            )}
                        </div>
                    </>
                )}
            </div>
        </div>
    );
};

