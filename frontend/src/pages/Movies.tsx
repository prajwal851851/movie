import React, { useState, useEffect, useRef } from 'react';
import { useSearchParams } from 'react-router-dom';
import { MovieCard } from '../components/MovieCard';
import { AdBanner } from '../components/AdBanner';
import { SkeletonGrid } from '../components/LoadingSpinner';
import { apiService } from '../services/api.service';
import { FilterDropdown } from '../components/FilterDropdown';
import { InstantSearch } from '../components/InstantSearch';
import { useApp } from '../context/AppContext';
import { SEOMeta } from '../components/SEOMeta';
import type { Movie } from '../types';

const ITEMS_PER_PAGE = 54; // Better for grids (divisible by 2, 3, 6, 9)

export const Movies: React.FC = () => {
    const { pageCache, setPageCacheData } = useApp();

    // Track if this is the very first mount to prevent race condition
    const isInitialMount = useRef(true);
    // Track if initial data from consolidated endpoint has been loaded
    const hasLoadedInitialData = useRef(false);

    const [movies, setMovies] = useState<Movie[]>(pageCache['movies']?.movies || []);
    const [loading, setLoading] = useState(!pageCache['movies']);
    const [loadingMore, setLoadingMore] = useState(false);
    const [nextCursor, setNextCursor] = useState<string | null>(null);
    const [hasMore, setHasMore] = useState(true);
    const [searchOpen, setSearchOpen] = useState(false);

    // Filters
    const [searchQuery, setSearchQuery] = useState('');
    const [yearFilter, setYearFilter] = useState('');
    const [years, setYears] = useState<number[]>([]);
    const [genreFilter, setGenreFilter] = useState('');
    const [genres, setGenres] = useState<string[]>([]);
    const [localSearchQuery, setLocalSearchQuery] = useState('');

    const [searchParams, setSearchParams] = useSearchParams();

    // Initial Sync from URL + Cache Restoration
    useEffect(() => {
        const urlGenre = searchParams.get('genre') || '';
        const urlSearch = searchParams.get('search') || searchParams.get('q') || '';
        const urlYear = searchParams.get('year') || '';

        // CRITICAL FIX: Skip calling loadMovies on initial mount
        // Let the initial data effect (below) handle the first load
        if (isInitialMount.current) {
            isInitialMount.current = false;
            // Just set the filter states from URL, don't load data yet
            setGenreFilter(urlGenre);
            setSearchQuery(urlSearch);
            setLocalSearchQuery(urlSearch);
            setYearFilter(urlYear);
            return;
        }

        // Restore from cache if returning to page with no filters
        if (!urlGenre && !urlSearch && !urlYear && pageCache['movies']) {
            const cached = pageCache['movies'];
            setMovies(cached.movies);
            setLoading(false);
            return;
        }

        setGenreFilter(urlGenre);
        setSearchQuery(urlSearch);
        setLocalSearchQuery(urlSearch);
        setYearFilter(urlYear);

        setMovies([]);
        setNextCursor(null);
        setHasMore(true);

        // Safe to call loadMovies now since initial mount is complete
        loadMovies(true, { genre: urlGenre, search: urlSearch, year: urlYear });
    }, [searchParams]);

    // Initial Load - OPTIMIZED: Single API call instead of 3 separate calls
    useEffect(() => {
        const init = async () => {
            try {
                // Single consolidated API call for years + genres + initial movies
                const pageData = await apiService.getMoviesPageData();
                setYears(pageData.years);
                const filteredGenres = pageData.genres.filter(g =>
                    !["Action & Adventure", "Sci-Fi & Fantasy", "Soap", "Talk", "War & Politics"].includes(g)
                );
                setGenres(filteredGenres);

                // Use initial movies from consolidated call if no filters
                const urlGenre = searchParams.get('genre') || '';
                const urlSearch = searchParams.get('search') || searchParams.get('q') || '';
                const urlYear = searchParams.get('year') || '';

                if (!urlGenre && !urlSearch && !urlYear && !pageCache['movies']) {
                    setMovies(pageData.movies);
                    setLoading(false);
                    setPageCacheData('movies', { movies: pageData.movies });
                    hasLoadedInitialData.current = true; // Mark as loaded
                }
            } catch (error) {
                console.error('Error loading movies page data:', error);
            }
        };
        init();
    }, []);

    // Filter Changes Logic (Debounced)
    useEffect(() => {
        if (loading && !searchParams.get('genre') && !searchParams.get('search') && !searchParams.get('year')) return;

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
    }, [searchQuery, yearFilter, genreFilter, setSearchParams]);

    const loadMovies = async (isReset: boolean = false, overrides?: { search?: string, genre?: string, year?: string }) => {
        const currentSearch = overrides?.search !== undefined ? overrides.search : searchQuery;
        const currentGenre = overrides?.genre !== undefined ? overrides.genre : genreFilter;
        const currentYear = overrides?.year !== undefined ? overrides.year : yearFilter;

        if (isReset) {
            if (!currentSearch && !currentGenre && !currentYear && pageCache['movies']) {
                // Already restored from cache or will be invisible fetch
            } else {
                setLoading(true);
            }
        } else {
            setLoadingMore(true);
        }

        try {
            let data;
            if (isReset && !currentSearch) {
                // Initial Smart Discovery Grid (Prioritizes History/Favorites + TMDB Hits)
                const discovery = await apiService.getDiscover(
                    'trending',
                    'movie',
                    undefined,
                    undefined,
                    currentYear || undefined,
                    currentGenre || undefined
                );
                data = { results: discovery, count: discovery.length, next: null };
            } else {
                data = await apiService.getMovies({
                    content_type: 'movie',
                    cursor: isReset ? undefined : nextCursor || undefined,
                    search: currentSearch || undefined,
                    year: currentYear ? parseInt(currentYear) : undefined,
                    year_min: (currentSearch || currentYear || currentGenre) ? undefined : 2011,
                    genre: currentGenre || undefined,
                    ordering: (currentSearch || currentGenre || currentYear) ? '-year,-imdb_id' : '-popularity'
                });
            }

            if (isReset) {
                setMovies(data.results);
            } else {
                setMovies(prev => [...prev, ...data.results]);
            }

            // Cache discovery results
            if (isReset && !currentSearch && !currentGenre && !currentYear) {
                setPageCacheData('movies', {
                    movies: data.results
                });
            }

            // Extract the cursor from the "next" URL
            if (data.next) {
                const url = new URL(data.next, window.location.origin);
                setNextCursor(url.searchParams.get('cursor'));
                setHasMore(true);
            } else {
                setNextCursor(null);
                setHasMore(false);
            }
        } catch (err) {
            console.error('Error loading movies:', err);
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
                title={searchQuery ? `Search: ${searchQuery} Movies` : (genreFilter ? `${genreFilter} Movies - StreamMux` : "Browse All Movies - StreamMux")}
                description={`Watch ${genreFilter || 'the latest'} movies for free on StreamMux. High quality HD streaming, no registration, no hidden fees.`}
                keywords={`watch movies online, ${genreFilter ? genreFilter + ' movies,' : ''} free movie streaming, streammux movies, hd movies online`}
                canonicalUrl="https://streammux.digital/movies"
            />
            {/* Filter Bar (Sticky) */}
            <div className="sticky top-[104px] md:top-[72px] z-40 px-6 py-4 flex flex-wrap items-center justify-between gap-4 bg-dark-900/95 backdrop-blur-md border-b border-white/5 shadow-lg transition-all duration-300">
                <div className="flex items-baseline gap-4">
                    <h2 className="text-2xl font-bold text-white">Movies</h2>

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
                                    placeholder="Search movies..."
                                    className="w-48 sm:w-64"
                                    contentType="movie"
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
            <div className="px-6 md:px-12 space-y-8 pt-10">
                {/* Ads Section */}
                <div className="mb-10 flex justify-center">
                    <AdBanner spot="a179ab2096c04f398466853e958bd24" desktopSpot="76dd0e57bb1142a28b4018d6f819315a" width="300" height="250" />
                </div>

                {/* Filters Row */}
                <div className="flex flex-wrap items-center gap-4 mb-10 p-6 bg-dark-800/30 rounded-3xl border border-white/5 backdrop-blur-xl sticky top-20 z-40 transition-all hover:bg-dark-800/50 shadow-2xl">
                    <h3 className="text-xl font-semibold text-gray-200 uppercase tracking-wider">
                        {searchQuery || yearFilter || genreFilter ? 'Search Results' : 'Explore All Movies'}
                    </h3>
                </div>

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
                            <div className="text-center py-20">
                                <p className="text-gray-400 text-xl font-medium">No titles found.</p>
                                <p className="text-gray-600 mt-2">Try adjusting your filters.</p>
                            </div>
                        )}

                        {/* Infinite Scroll Loader & End Message */}
                        <div className="mt-16 flex flex-col items-center justify-center py-10 border-t border-white/5">
                            {loadingMore && (
                                <div className="flex items-center gap-3 text-gray-400">
                                    <div className="w-6 h-6 border-2 border-primary border-t-transparent rounded-full animate-spin"></div>
                                    <span className="font-bold tracking-widest text-xs uppercase">Loading More...</span>
                                </div>
                            )}

                            {!hasMore && movies.length > 0 && (
                                <div className="text-center space-y-2 py-4">
                                    <p className="text-gray-500 text-sm font-medium tracking-widest uppercase opacity-50">
                                        "End of content. Loading more content may slow down the website; please use the search bar to find your favorite content.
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
