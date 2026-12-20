// API service for communicating with Django backend

import type { Movie, ApiResponse, MovieFilters, Review } from '../types';

let API_BASE = import.meta.env.VITE_API_BASE_URL || '';
// Remove any trailing slashes first
API_BASE = API_BASE.replace(/\/+$/, '');

if (API_BASE) {
    // If it doesn't already end with /api, add it
    if (!API_BASE.endsWith('/api')) {
        API_BASE += '/api';
    }
} else {
    // Fallback for local development if env var is missing
    API_BASE = '/api';
}

class ApiService {
    private cache = new Map<string, { data: any; timestamp: number }>();
    private inflightRequests = new Map<string, Promise<any>>();
    private refreshPromise: Promise<boolean> | null = null;
    private readonly CACHE_TTL = 5 * 60 * 1000; // 5 minutes in milliseconds

    /**
     * Clear all cached data
     */
    clearCache() {
        this.cache.clear();
    }

    /**
     * Check if cache entry is still valid
     */
    private isCacheValid(cacheKey: string): boolean {
        const cached = this.cache.get(cacheKey);
        if (!cached) return false;
        return Date.now() - cached.timestamp < this.CACHE_TTL;
    }

    /**
     * Initialize CSRF token by fetching it from the backend
     * Should be called when the app loads
     */
    async initCSRF() {
        try {
            await fetch(`${API_BASE}/auth/csrf-token/`, {
                method: 'GET',
                credentials: 'include', // Essential to receive the cookie
            });
        } catch (err) {
            console.warn('⚠️ Failed to initialize CSRF token:', err);
        }
    }

    /**
     * Check if a request is cached
     */
    hasCache(path: string, auth: boolean = true): boolean {
        return this.cache.has(`${path}-${auth}`);
    }

    /**
     * Fetch movies with filters and pagination
     */
    async getMovies(filters: MovieFilters = {}): Promise<ApiResponse<Movie>> {
        const params = new URLSearchParams();
        // Remove _t for cached requests for non-random ordering
        if (filters.ordering === 'random') {
            params.append('_t', Date.now().toString());
        }

        if (filters.cursor) params.append('cursor', filters.cursor);
        if (filters.limit) params.append('limit', filters.limit.toString());
        if (filters.offset !== undefined) params.append('offset', filters.offset.toString());
        if (filters.content_type) params.append('content_type', filters.content_type);
        if (filters.search) params.append('search', filters.search);
        if (filters.year) params.append('year', filters.year.toString());
        if (filters.year_from) params.append('year_from', filters.year_from.toString());
        if (filters.year_to) params.append('year_to', filters.year_to.toString());
        if (filters.source_site) params.append('source_site', filters.source_site);
        if (filters.ordering) params.append('ordering', filters.ordering);
        if (filters.genre) params.append('genre', filters.genre);
        if (filters.imdb_ids) params.append('imdb_ids', filters.imdb_ids);
        if (filters.is_kids) params.append('is_kids', 'true');
        if (filters.is_upcoming) params.append('is_upcoming', 'true');
        if (filters.year_min) params.append('year_min', filters.year_min.toString());
        if (filters.year_max) params.append('year_max', filters.year_max.toString());
        if (filters.simple) params.append('simple', 'true');
        if (filters.exclude_ids) params.append('exclude_ids', filters.exclude_ids);
        if (filters.exclude_titles) params.append('exclude_titles', filters.exclude_titles);

        const url = `/movies/?${params}`;
        return this.request(url, 'GET', null, true);
    }

    /**
     * Get movie details by IMDb ID
     */
    async getMovieDetails(imdbId: string): Promise<Movie> {
        return this.request(`/movies/${imdbId}/`, 'GET', null, true);
    }

    /**
     * Get streaming links for a movie
     */
    async getStreamingLinks(imdbId: string): Promise<Movie> {
        return this.request(`/watch/${imdbId}/?_t=${Date.now()}`, 'GET', null, true);
    }

    /**
     * Get TMDB metadata independently (synopsis, directors, etc.)
     * Used for lazy-loading on the watch page
     */
    async getTmdbMetadata(imdbId: string): Promise<{ synopsis: string; metadata: any }> {
        return this.request(`/movies/${imdbId}/tmdb_metadata/`, 'GET', null, false);
    }

    /**
     * Get combined home page data (optimized single endpoint)
     */
    async getHomeData(): Promise<{
        hero: Movie[];
        new_releases: Movie[];
        popular_series: Movie[];
        animation: Movie[];
        trending: Movie[];
        hollywood: Movie[];
        bollywood: Movie[];
        all_time_popular: Movie[];
        popular_picks: Movie[];
        all_time_best_tv: Movie[];
    }> {
        return this.request(`/home/?v=13`, 'GET', null, false);
    }

    /**
     * Get consolidated Movies page data (optimized single endpoint)
     */
    async getMoviesPageData(): Promise<{
        years: number[];
        genres: string[];
        movies: Movie[];
    }> {
        return this.request(`/movies-page-data/?v=4`, 'GET', null, false);
    }

    /**
     * Get consolidated Series page data (optimized single endpoint)
     */
    async getSeriesPageData(): Promise<{
        years: number[];
        genres: string[];
        series: Movie[];
    }> {
        return this.request(`/series-page-data/?v=4`, 'GET', null, false);
    }

    /**
     * Get consolidated Animation page data (optimized single endpoint)
     */
    async getAnimationPageData(): Promise<{
        years: number[];
        genres: string[];
        animation: Movie[];
    }> {
        return this.request(`/kids-page-data/?v=4`, 'GET', null, false);
    }

    /**
     * Get consolidated Trending page data (optimized single endpoint)
     */
    async getTrendingPageData(): Promise<{
        years: number[];
        genres: string[];
        trending: Movie[];
    }> {
        return this.request(`/trending-page-data/?v=3`, 'GET', null, false);
    }

    /**
     * Get available years for filtering
     */
    async getYears(): Promise<number[]> {
        return this.request(`/movies/years/`, 'GET', null, false);
    }

    /**
     * Get available genres for filtering
     */
    async getGenres(): Promise<string[]> {
        return this.request(`/movies/genres/`, 'GET', null, false);
    }

    /**
     * Get AI recommendations for the user
     */
    async getRecommendations(contentType?: string, isAnimation?: boolean, auth: boolean = true, movieId?: string): Promise<Movie[]> {
        const query = new URLSearchParams();
        if (contentType) query.append('content_type', contentType);
        if (isAnimation) query.append('is_kids', 'true');
        if (movieId) query.append('movie_id', movieId);

        return this.request(`/recs/suggested/?${query.toString()}`, 'GET', null, auth);
    }

    /**
     * Fetch discovery lists (trending, popular, etc.) synced with TMDB
     */
    async getDiscover(category: string, media_type: string = 'movie', genre_id?: string, mode?: string, year?: string, genre_name?: string, personal: boolean = true): Promise<Movie[]> {
        const query = new URLSearchParams();
        query.append('category', category);
        query.append('media_type', media_type);
        if (genre_id) query.append('genre_id', genre_id);
        if (mode) query.append('mode', mode);
        if (year) query.append('year', year);
        if (genre_name) query.append('genre', genre_name);
        if (!personal) query.append('personal', 'false');

        return this.request(`/recs/discover/?${query.toString()}`, 'GET', null, true);
    }

    /**
     * Get fast search suggestions (for dropdown)
     */
    async getSuggestions(searchQuery: string, contentType?: string): Promise<Movie[]> {
        const params = new URLSearchParams();
        params.append('q', searchQuery);
        if (contentType) params.append('content_type', contentType);

        return this.request(`/movies/suggestions/?${params.toString()}`, 'GET', null, false);
    }

    /**
     * Get similar movies based on a movie/series name
     * Returns the matched source movie and a list of similar movies
     */
    async getSimilarMovies(query: string): Promise<{
        source_movie: Movie;
        similar: Movie[];
        count: number;
    }> {
        return this.request(`/recs/similar_to/?query=${encodeURIComponent(query)}`, 'GET', null, false);
    }

    /**
     * Auth Methods
     */
    async login(data: any) {
        return this.request('/auth/login/', 'POST', data, false);
    }

    async register(data: any) {
        return this.request('/auth/register/', 'POST', data, false);
    }

    async verifyOTP(email: string, otp_code: string) {
        return this.request('/auth/verify-otp/', 'POST', { email, otp_code }, false);
    }

    async resendOTP(email: string) {
        return this.request('/auth/resend-otp/', 'POST', { email }, false);
    }

    async forgotPassword(email: string) {
        return this.request('/auth/forgot-password/', 'POST', { email }, false);
    }

    async resetPassword(data: any) {
        return this.request('/auth/reset-password/', 'POST', data, false);
    }

    async getProfile() {
        return this.request('/auth/profile/', 'GET');
    }

    /**
     * User specific content methods
     */
    async getWatchlist() {
        return this.request('/watchlist/', 'GET');
    }

    async addToWatchlist(movieId: string) {
        return this.request('/watchlist/', 'POST', { movie: movieId });
    }

    async removeFromWatchlist(id: number) {
        return this.request(`/watchlist/${id}/`, 'DELETE');
    }

    async getFavorites() {
        return this.request('/favorites/', 'GET');
    }

    async addToFavorites(movieId: string) {
        return this.request('/favorites/', 'POST', { movie: movieId });
    }

    async removeFromFavorites(id: number) {
        return this.request(`/favorites/${id}/`, 'DELETE');
    }

    async getHistory() {
        return this.request('/history/', 'GET');
    }

    async updateHistory(data: any) {
        return this.request('/history/', 'POST', data);
    }

    async deleteHistoryItem(id: number) {
        return this.request(`/history/${id}/`, 'DELETE');
    }

    async clearAllHistory() {
        return this.request('/history/clear_all/', 'DELETE');
    }

    async getImdbRating(imdbId: string): Promise<{ imdb_rating: number | null, source?: string }> {
        return this.request(`/imdb-rating/${imdbId}/`, 'GET', null, false); // No auth required
    }

    async getTmdbReviews(imdbId: string): Promise<{ reviews: any[] }> {
        return this.request(`/tmdb-reviews/${imdbId}/`, 'GET', null, false); // No auth required
    }

    async getTmdbDiscussions(imdbId: string): Promise<{ discussions: any[] }> {
        return this.request(`/tmdb-discussions/${imdbId}/`, 'GET', null, false); // No auth required
    }

    async getTmdbThreadReplies(path: string): Promise<{ replies: any[] }> {
        return this.request(`/tmdb-discussion-thread/?path=${encodeURIComponent(path)}`, 'GET', null, false);
    }

    async getTmdbCast(imdbId: string): Promise<{ cast: any[] }> {
        return this.request(`/tmdb-cast/${imdbId}/`, 'GET', null, false);
    }

    async getPersonDetails(personId: number): Promise<any> {
        return this.request(`/person/${personId}/`, 'GET', null, false);
    }

    async getPersonCredits(personId: number): Promise<{ credits: any[] }> {
        return this.request(`/person/${personId}/credits/`, 'GET', null, false);
    }

    async getTmdbExternalIds(mediaType: string, tmdbId: number): Promise<any> {
        return this.request(`/tmdb-to-imdb/${mediaType}/${tmdbId}/`, 'GET', null, false);
    }

    async getReviews(imdbId: string): Promise<Review[]> {
        return this.request(`/reviews/?movie=${imdbId}`, 'GET', null, false);
    }

    async postReview(data: { movie: string; rating: number; comment: string }) {
        return this.request('/reviews/', 'POST', data);
    }


    async getUserStatus(imdbId: string) {
        return this.request(`/movies/${imdbId}/user_status/`, 'GET');
    }

    async toggleInteraction(movieId: string, interactionType: 'like' | 'dislike') {
        return this.request('/interactions/toggle/', 'POST', {
            movie: movieId,
            interaction_type: interactionType
        });
    }

    async updateReview(id: number, data: { rating: number; comment: string }) {
        return this.request(`/reviews/${id}/`, 'PATCH', data);
    }

    async deleteReview(id: number) {
        return this.request(`/reviews/${id}/`, 'DELETE');
    }

    async askAI(message: string, mode: string = 'normal'): Promise<{ reply: string }> {
        return this.request('/chatbot/query/', 'POST', { message, mode });
    }

    // Watch Party
    async createRoom(movieId: string) {
        return this.request('/watch-party/rooms/', 'POST', { movie: movieId });
    }

    async getRoom(code: string) {
        return this.request(`/watch-party/rooms/${code}/`, 'GET');
    }

    /**
     * Helper for authenticated requests with optional caching
     */
    private async request(path: string, method: string = 'GET', body: any = null, auth: boolean = true): Promise<any> {
        const cacheKey = `${path}-${auth}`;

        // 1. Cache Check (for GET requests only) - AGGRESSIVE CACHING ENABLED BY DEFAULT
        if (method === 'GET' && this.isCacheValid(cacheKey)) {
            // Return a deep copy to prevent accidental mutations of cached data
            return JSON.parse(JSON.stringify(this.cache.get(cacheKey)!.data));
        }

        // 2. Inflight Deduplication (for GET requests only)
        // If a GET request for this cacheKey is already in progress, return the existing promise.
        if (method === 'GET' && this.inflightRequests.has(cacheKey)) {
            return this.inflightRequests.get(cacheKey);
        }

        // 3. Execute the request and handle caching/inflight status
        const requestPromise = (async () => {
            try {
                const res = await this.executeRequest(path, method, body, auth);
                // Cache ALL GET requests with timestamp (5 min TTL)
                if (method === 'GET') {
                    this.cache.set(cacheKey, {
                        data: JSON.parse(JSON.stringify(res)),
                        timestamp: Date.now()
                    });
                }
                return res;
            } finally {
                // Remove the request from inflightRequests once it's settled (resolved or rejected)
                if (method === 'GET') {
                    this.inflightRequests.delete(cacheKey);
                }
            }
        })();

        // If it's a GET request, store the promise in inflightRequests
        if (method === 'GET') {
            this.inflightRequests.set(cacheKey, requestPromise);
        }

        return requestPromise;
    }

    /**
     * Internal request execution with full logic (auth, refresh, error handling)
     */
    private async executeRequest(path: string, method: string = 'GET', body: any = null, auth: boolean = true): Promise<any> {
        const headers: Record<string, string> = {
            'Content-Type': 'application/json',
        };

        if (auth) {
            const token = localStorage.getItem('access_token');
            if (token) {
                headers['Authorization'] = `Bearer ${token}`;
            }
        }

        // Add CSRF token for state-changing requests
        if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) {
            const csrfToken = this.getCsrfToken();
            if (csrfToken) {
                headers['X-CSRFToken'] = csrfToken;
            }
        }

        const options: RequestInit = {
            method,
            headers,
            // Removed credentials: 'include' because we are using JWT in the Authorization header.
            // Including credentials (cookies) in cross-origin requests requires strict CORS settings 
            // that are often blocked in production environments.
        };

        if (body) {
            options.body = JSON.stringify(body);
        }

        const fullUrl = `${API_BASE}${path}`;
        console.log(`🌐 [ApiService] ${method} ${fullUrl}`);

        let response: Response;
        try {
            response = await fetch(fullUrl, options);
        } catch (fetchError: any) {
            console.error(`🚨 [ApiService] NETWORK ERROR for ${fullUrl}:`, fetchError);
            throw new Error(`Cloud connection failed: ${fetchError.message || 'Unknown network error'}`);
        }

        // Handle Token Expiry (401 Unauthorized)
        if (response.status === 401 && auth && !path.includes('/auth/login')) {
            console.warn(`🔄 [ApiService] Token expired, attempting refresh...`);

            // Deduplicate refresh calls
            if (!this.refreshPromise) {
                this.refreshPromise = this.refreshToken();
            }

            const refreshed = await this.refreshPromise;

            // Only the first one to finish sets it back to null
            if (this.refreshPromise) {
                this.refreshPromise = null;
            }

            if (refreshed) {
                const newToken = localStorage.getItem('access_token');
                if (newToken) {
                    (options.headers as any)['Authorization'] = `Bearer ${newToken}`;
                    response = await fetch(fullUrl, options);
                }
            } else {
                console.error(`❌ [ApiService] Refresh failed, logging out.`);
                localStorage.removeItem('access_token');
                localStorage.removeItem('refresh_token');
                localStorage.removeItem('user_data');
                if (!window.location.pathname.includes('/login') && window.location.pathname !== '/') {
                    window.location.href = '/login';
                } else if (method === 'GET') {
                    // If we are on home/login and a GET request failed, try once more without auth
                    delete (options.headers as any)['Authorization'];
                    response = await fetch(fullUrl, options);
                }
            }
        }

        if (response.status === 204) return null;

        if (!response.ok) {
            const errorText = await response.text();
            console.error(`❌ [ApiService] ERROR ${response.status} for ${fullUrl}:`, errorText);

            let errorMessage = `Server Error (${response.status})`;
            try {
                const errorData = JSON.parse(errorText);
                if (typeof errorData === 'object' && errorData !== null) {
                    errorMessage = errorData.error || errorData.message || errorData.detail || errorMessage;
                }
            } catch (e) {
                // Not JSON
            }
            throw new Error(errorMessage);
        }

        const data = await response.json();
        return data;
    }

    /**
     * Refresh the access token
     */
    private async refreshToken(): Promise<boolean> {
        const refresh = localStorage.getItem('refresh_token');
        if (!refresh) return false;

        try {
            const response = await fetch(`${API_BASE}/auth/token/refresh/`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ refresh })
            });

            if (response.ok) {
                const data = await response.json();
                localStorage.setItem('access_token', data.access);
                if (data.refresh) {
                    localStorage.setItem('refresh_token', data.refresh);
                }
                return true;
            }
            return false;
        } catch (err) {
            console.error("Token refresh failed", err);
            return false;
        }
    }

    /**
     * Build proxy URL for problematic servers
     * Returns absolute URL to backend player proxy
     */
    getProxyUrl(imdbId: string, linkId: number): string {
        const backendBase = API_BASE.replace(/\/api$/, '');
        return `${backendBase}/player/${imdbId}/${linkId}/`;
    }

    /**
     * Refresh all sites (trigger scraping)
     */
    async refreshAllSites(): Promise<{ status: string; message: string }> {
        const csrfToken = this.getCsrfToken();
        const response = await fetch(`${API_BASE}/movies/refresh/`, {
            method: 'POST',
            headers: {
                'X-CSRFToken': csrfToken,
                'Content-Type': 'application/json',
            },
        });
        if (!response.ok) throw new Error('Failed to refresh sites');
        return response.json();
    }

    /**
     * Refresh specific site
     */
    async refreshSite(site: string): Promise<{ status: string; message: string }> {
        const csrfToken = this.getCsrfToken();
        const response = await fetch(`${API_BASE}/movies/refresh-site/`, {
            method: 'POST',
            headers: {
                'X-CSRFToken': csrfToken,
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ site }),
        });
        if (!response.ok) throw new Error('Failed to refresh site');
        return response.json();
    }

    /**
     * Submit optional site feedback (guests and logged-in users).
     */
    async submitFeedback(data: {
        message: string;
        category?: string;
        rating?: number;
        email?: string;
        page_url?: string;
    }): Promise<{ message: string }> {
        await this.initCSRF();
        const sendAuth = !!localStorage.getItem('access_token');
        return this.request('/auth/feedback/', 'POST', data, sendAuth);
    }

    /**
     * Get CSRF token from cookies
     */
    private getCsrfToken(): string {
        const name = 'csrftoken';
        const cookies = document.cookie.split(';');
        for (const cookie of cookies) {
            const trimmed = cookie.trim();
            if (trimmed.startsWith(name + '=')) {
                return decodeURIComponent(trimmed.substring(name.length + 1));
            }
        }
        return '';
    }
}


export const apiService = new ApiService();
