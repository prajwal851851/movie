// Type definitions for the movie streaming application

export interface Movie {
    imdb_id: string;
    title: string;
    year?: number;
    synopsis?: string;
    poster_url?: string;  // DEPRECATED: Used by detail views, will be phased out
    poster?: string;  // OPTIMIZED: Filename only (e.g., "abc123.jpg"), construct full URL with getPosterUrl()
    content_type: 'movie' | 'series';
    source_site: string;
    source_url?: string;
    links: StreamingLink[];
    reviews?: Review[];
    average_rating?: number;
    likes_count?: number;
    dislikes_count?: number;
    imdb_rating?: number;
    user_interaction?: 'like' | 'dislike' | null;
    created_at?: string;
    updated_at?: string;
    metadata?: SeriesMetadata;
    is_kids?: boolean;
}

/**
 * Helper function to construct full poster URL from filename
 * Backend sends only filename to reduce egress (Phase 2 optimization)
 */
export const getPosterUrl = (movie: Movie): string => {
    // If movie has optimized 'poster' field
    if (movie.poster) {
        // Check if it's already a full URL (custom/Nepali movies)
        if (movie.poster.startsWith('http://') || movie.poster.startsWith('https://')) {
            return movie.poster;  // Already a full URL, use as-is
        }
        // Otherwise, construct TMDB URL from filename
        return `https://image.tmdb.org/t/p/w500/${movie.poster}`;
    }
    // Fallback to poster_url for backwards compatibility
    return movie.poster_url || '';
};

export interface SeriesMetadata {
    seasons: Season[];
    number_of_episodes?: number;
    number_of_seasons?: number;
    status?: string;
    genres?: string[];
}

export interface Season {
    season_number: number;
    episode_count: number;
    name?: string;
    air_date?: string;
    poster_path?: string;
}

export interface StreamingLink {
    id: number;
    stream_url: string;
    server_name: string;
    quality: string;
    language: string;
    is_active: boolean;
    needs_proxy?: boolean;
    proxy_url?: string;
    link_id?: number;
    season?: number;
    episode?: number;
}

export interface Review {
    id: number;
    movie: string; // IMDB ID
    user: number;
    user_email: string;
    user_name: string;
    rating: number; // 1-5
    comment: string;
    created_at: string;
    updated_at: string;
}

export interface WatchProgress {
    imdb_id: string;
    progress: number; // 0-100
    currentTime?: number; // actual seconds
    season?: number;
    episode?: number;
    timestamp: number;
    title: string;
    poster_url?: string;
    contentType?: 'movie' | 'series';
}

export interface Download {
    imdb_id: string;
    title: string;
    poster_url?: string;
    size: number; // in MB
    progress: number; // 0-100
    status: 'downloading' | 'completed' | 'paused' | 'failed';
}

export interface UserPreferences {
    theme: 'dark' | 'light';
    language: string;
    subtitles: boolean;
    autoplay: boolean;
    quality: 'auto' | 'hd' | 'sd';
}

export interface AppState {
    movies: Movie[];
    favorites: string[]; // IMDb IDs
    myList: string[];
    downloads: Download[];
    watchHistory: WatchProgress[];
    preferences: UserPreferences;
    pageCache: Record<string, any>;
}

export interface ApiResponse<T> {
    results: T[];
    count: number;
    next: string | null;
    previous: string | null;
}

export interface Stats {
    total_movies: number;
    total_series: number;
    total_items: number;
    site_distribution: Record<string, {
        movie: number;
        series: number;
        total: number;
    }>;
    items_with_links: number;
    total_streaming_links: number;
    broken_links: number;
    engagement: {
        total_reviews: number;
        total_likes: number;
        total_dislikes: number;
    };
    genres: {
        overall: Record<string, number>;
        movie: Record<string, number>;
        series: Record<string, number>;
    };
    growth: {
        last_24h: number;
        last_7d: number;
        last_30d: number;
    };
    distribution: {
        quality: Record<string, number>;
        years: Record<string, number>;
    };
    servers: Record<string, number>;
    last_sync: string;
}

export interface MovieFilters {
    content_type?: 'movie' | 'series';
    search?: string;
    year?: number;
    year_from?: number;
    year_to?: number;
    source_site?: string;
    limit?: number;
    offset?: number;
    cursor?: string;
    ordering?: string;
    genre?: string;
    imdb_ids?: string;
    is_kids?: boolean;
    is_upcoming?: boolean;
    year_min?: number;
    year_max?: number;
    simple?: boolean;
}

export interface ChatMessage {
    id: number;
    user_email: string;
    message: string;
    timestamp: string;
}

export interface Room {
    code: string;
    movie: string;
    movie_details: Movie;
    host: number;
    host_email: string;
    is_playing: boolean;
    current_time: number;
    current_season?: number;
    current_episode?: number;
    messages: ChatMessage[];
    created_at: string;
}
