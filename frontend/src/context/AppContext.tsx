// Global application context for state management

import React, { createContext, useContext, useState, useEffect, ReactNode } from 'react';
import { useNavigate } from 'react-router-dom';
import type { AppState, WatchProgress, Download, UserPreferences } from '../types';
import { useAuth } from './AuthContext';
import { apiService } from '../services/api.service';

interface AppContextType extends AppState {
    // Favorites
    toggleFavorite: (imdbId: string) => void;
    isFavorite: (imdbId: string) => boolean;

    // My List
    addToList: (imdbId: string) => void;
    removeFromList: (imdbId: string) => void;
    isInList: (imdbId: string) => boolean;

    // Watch Progress
    setProgress: (imdbId: string, progress: number, title: string, posterUrl?: string, currentTime?: number, season?: number, episode?: number, contentType?: 'movie' | 'series') => void;
    getProgress: (imdbId: string) => number;
    getWatchItem: (imdbId: string) => WatchProgress | undefined;
    removeFromHistory: (imdbId: string) => void;
    clearHistory: () => void;

    // Downloads
    addDownload: (download: Download) => void;
    removeDownload: (imdbId: string) => void;
    updateDownloadProgress: (imdbId: string, progress: number) => void;

    // Preferences
    updatePreferences: (prefs: Partial<UserPreferences>) => void;

    // Page Caching for fast navigation
    pageCache: Record<string, any>;
    setPageCacheData: (key: string, data: any) => void;

}

const defaultPreferences: UserPreferences = {
    theme: 'dark',
    language: 'en',
    subtitles: true,
    autoplay: true,
    quality: 'auto',
};

const defaultState: AppState = {
    movies: [],
    favorites: [],
    myList: [],
    downloads: [],
    watchHistory: [],
    preferences: defaultPreferences,
    pageCache: {},
};

const AppContext = createContext<AppContextType | undefined>(undefined);

export const AppProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
    const { isAuthenticated, loading: authLoading } = useAuth();
    const navigate = useNavigate();
    const [state, setState] = useState<AppState>(defaultState);
    const [isInitialized, setIsInitialized] = useState(false);
    const [feedbackMovie, setFeedbackMovie] = useState<Movie | null>(null);

    // Initial load logic
    useEffect(() => {
        if (authLoading) return;

        if (isAuthenticated) {
            // Logged in: Fetch from backend
            fetchUserData();
        } else {
            // Guest: Load from localStorage
            const saved = localStorage.getItem('appState');
            if (saved) {
                try {
                    const parsed = JSON.parse(saved);
                    if (parsed.watchHistory) parsed.watchHistory = parsed.watchHistory.slice(0, 8);
                    if (parsed.myList) parsed.myList = parsed.myList.slice(0, 12);
                    if (parsed.favorites) parsed.favorites = parsed.favorites.slice(0, 12);
                    setState(prev => ({ ...prev, ...parsed }));
                } catch (e) {
                    console.error("Failed to parse appState", e);
                }
            }
        }
        setIsInitialized(true);
    }, [isAuthenticated, authLoading]);

    const fetchUserData = async () => {
        try {
            const [favsRes, wlRes, histRes] = await Promise.all([
                apiService.getFavorites(),
                apiService.getWatchlist(),
                apiService.getHistory()
            ]);

            // Handle potential pagination (DRF results key)
            const favs = Array.isArray(favsRes) ? favsRes : (favsRes?.results || []);
            const wl = Array.isArray(wlRes) ? wlRes : (wlRes?.results || []);
            const hist = Array.isArray(histRes) ? histRes : (histRes?.results || []);

            setState(prev => ({
                ...prev,
                favorites: favs.map((f: any) => f.movie).slice(0, 12),
                myList: wl.map((w: any) => w.movie).slice(0, 12),
                watchHistory: hist.map((h: any) => {
                    if (!h.movie_details) return null;
                    return {
                        imdb_id: h.movie,
                        progress: h.progress,
                        currentTime: h.current_time,
                        season: h.season,
                        episode: h.episode,
                        timestamp: h.last_watched ? new Date(h.last_watched).getTime() : Date.now(),
                        title: h.movie_details.title,
                        poster_url: h.movie_details.poster_url,
                        contentType: h.movie_details.contentType || h.movie_details.content_type
                    };
                }).filter((h: any) => h !== null).slice(0, 8)
            }));
        } catch (err) {
            console.error("Failed to fetch user data", err);
        }
    };

    // Save to localStorage only for guests and only after initialization
    useEffect(() => {
        if (isInitialized && !isAuthenticated && !authLoading) {
            localStorage.setItem('appState', JSON.stringify(state));
        }
    }, [state, isAuthenticated, authLoading, isInitialized]);

    const requireAuth = () => {
        if (!isAuthenticated) {
            navigate('/login');
            return false;
        }
        return true;
    };

    // Favorites
    const toggleFavorite = async (imdbId: string) => {
        if (!requireAuth()) return;

        const isFav = state.favorites.includes(imdbId);

        // Optimistic Update
        setState(prev => ({
            ...prev,
            favorites: isFav
                ? prev.favorites.filter(id => id !== imdbId)
                : [...prev.favorites, imdbId],
        }));

        try {
            if (isFav) {
                // Find internal ID for deletion
                const res = await apiService.getFavorites();
                const favs = Array.isArray(res) ? res : (res?.results || []);
                const favItem = favs.find((f: any) => f.movie === imdbId);
                if (favItem) {
                    await apiService.removeFromFavorites(favItem.id);
                }
            } else {
                await apiService.addToFavorites(imdbId);
            }
        } catch (err: any) {
            console.error("Failed to toggle favorite", err);

            // Show error message to user if it's a limit error
            const errorMsg = err.response?.data?.error || err.message;
            if (errorMsg && errorMsg.includes('can only add')) {
                alert(errorMsg);
            }

            // Revert on error
            setState(prev => ({
                ...prev,
                favorites: isFav
                    ? [...prev.favorites, imdbId]
                    : prev.favorites.filter(id => id !== imdbId),
            }));
        }
    };

    const isFavorite = (imdbId: string) => state.favorites.includes(imdbId);

    // My List
    const addToList = async (imdbId: string) => {
        if (!requireAuth()) return;

        if (!state.myList.includes(imdbId)) {
            // Optimistic Update
            setState(prev => ({ ...prev, myList: [...prev.myList, imdbId] }));

            try {
                await apiService.addToWatchlist(imdbId);
            } catch (err: any) {
                console.error("Failed to add to list", err);

                // Show error message to user if it's a limit error
                const errorMsg = err.response?.data?.error || err.message;
                if (errorMsg && errorMsg.includes('can only add')) {
                    alert(errorMsg);
                }

                // Revert
                setState(prev => ({ ...prev, myList: prev.myList.filter(id => id !== imdbId) }));
            }
        }
    };

    const removeFromList = async (imdbId: string) => {
        if (!requireAuth()) return;

        // Optimistic Update
        const originalList = [...state.myList];
        setState(prev => ({
            ...prev,
            myList: prev.myList.filter(id => id !== imdbId),
        }));

        try {
            const res = await apiService.getWatchlist();
            const wl = Array.isArray(res) ? res : (res?.results || []);
            const wlItem = wl.find((w: any) => w.movie === imdbId);
            if (wlItem) {
                await apiService.removeFromWatchlist(wlItem.id);
            }
        } catch (err) {
            console.error("Failed to remove from list", err);
            // Revert
            setState(prev => ({ ...prev, myList: originalList }));
        }
    };

    const isInList = (imdbId: string) => state.myList.includes(imdbId);

    // Watch Progress
    const setProgress = async (
        imdbId: string,
        progress: number,
        title: string,
        posterUrl?: string,
        currentTime?: number,
        season?: number,
        episode?: number,
        contentType?: 'movie' | 'series'
    ) => {
        // Local update first
        const updatedItem: WatchProgress = {
            imdb_id: imdbId,
            progress: progress || 0,
            currentTime: currentTime || 0,
            season,
            episode,
            contentType,
            timestamp: Date.now(),
            title,
            poster_url: posterUrl,
        };

        setState(prev => {
            const filtered = prev.watchHistory.filter(w => w.imdb_id !== imdbId);
            return {
                ...prev,
                watchHistory: [updatedItem, ...filtered].slice(0, 8),
            };
        });

        // Sync to backend if authenticated
        if (isAuthenticated) {
            try {
                await apiService.updateHistory({
                    movie: imdbId,
                    progress,
                    current_time: currentTime,
                    season,
                    episode
                });
            } catch (err) {
                console.error("Failed to sync history", err);
            }
        }
    };

    const getWatchItem = (imdbId: string) => state.watchHistory.find(w => w.imdb_id === imdbId);

    const removeFromHistory = async (imdbId: string) => {
        // Optimistic update
        const originalHistory = [...state.watchHistory];
        setState(prev => ({
            ...prev,
            watchHistory: prev.watchHistory.filter(w => w.imdb_id !== imdbId)
        }));

        if (isAuthenticated) {
            try {
                const res = await apiService.getHistory();
                const hist = Array.isArray(res) ? res : (res?.results || []);
                const item = hist.find((h: any) => h.movie === imdbId);
                if (item) {
                    await apiService.deleteHistoryItem(item.id);
                }
            } catch (err) {
                console.error("Failed to remove from history", err);
                setState(prev => ({ ...prev, watchHistory: originalHistory }));
            }
        }
    };

    const clearHistory = async () => {
        const originalHistory = [...state.watchHistory];
        setState(prev => ({ ...prev, watchHistory: [] }));

        if (isAuthenticated) {
            try {
                await apiService.clearAllHistory();
            } catch (err) {
                console.error("Failed to clear history", err);
                setState(prev => ({ ...prev, watchHistory: originalHistory }));
            }
        }
    };

    const getProgress = (imdbId: string): number => {
        const item = state.watchHistory.find(w => w.imdb_id === imdbId);
        return item?.progress || 0;
    };

    // Downloads
    const addDownload = (download: Download) => {
        if (!state.downloads.find(d => d.imdb_id === download.imdb_id)) {
            setState(prev => ({ ...prev, downloads: [...prev.downloads, download] }));
        }
    };

    const removeDownload = (imdbId: string) => {
        setState(prev => ({
            ...prev,
            downloads: prev.downloads.filter(d => d.imdb_id !== imdbId),
        }));
    };

    const updateDownloadProgress = (imdbId: string, progress: number) => {
        setState(prev => ({
            ...prev,
            downloads: prev.downloads.map(d =>
                d.imdb_id === imdbId ? { ...d, progress } : d
            ),
        }));
    };

    // Preferences
    const updatePreferences = (prefs: Partial<UserPreferences>) => {
        setState(prev => ({
            ...prev,
            preferences: { ...prev.preferences, ...prefs },
        }));
    };

    const value: AppContextType = {
        ...state,
        toggleFavorite,
        isFavorite,
        addToList,
        removeFromList,
        isInList,
        setProgress,
        getProgress,
        getWatchItem,
        removeFromHistory,
        clearHistory,
        addDownload,
        removeDownload,
        updateDownloadProgress,
        updatePreferences,
        pageCache: state.pageCache,
        setPageCacheData: (key: string, data: any) => setState(prev => ({
            ...prev,
            pageCache: { ...prev.pageCache, [key]: data }
        })),
    };

    return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
};

export const useApp = () => {
    const context = useContext(AppContext);
    if (!context) {
        throw new Error('useApp must be used within AppProvider');
    }
    return context;
};
