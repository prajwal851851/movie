// Home page - Hero section + multiple carousels

import React, { useState, useEffect } from 'react';
import { HeroSlider } from '../components/HeroSlider';
import { MovieCarousel } from '../components/MovieCarousel';
import { ContinueWatchingSidebar } from '../components/ContinueWatchingSidebar';
import { SkeletonHero, SkeletonCarousel } from '../components/LoadingSpinner';
import { apiService } from '../services/api.service';
import { useAuth } from '../context/AuthContext';
import { useApp } from '../context/AppContext';
import { AIChatBot } from '../components/AIChatBot';
import type { Movie } from '../types';

export const Home: React.FC = () => {
    const { isAuthenticated } = useAuth();
    const { watchHistory, favorites, pageCache, setPageCacheData } = useApp();
    const homeData = pageCache['home'] || {};

    const [loading, setLoading] = useState(!pageCache['home']);
    const [heroMovies, setHeroMovies] = useState<Movie[]>(homeData.heroMovies || []);
    const [newReleases, setNewReleases] = useState<Movie[]>(homeData.newReleases || []);
    const [popularSeries, setPopularSeries] = useState<Movie[]>(homeData.popularSeries || []);
    const [animationContent, setAnimationContent] = useState<Movie[]>(homeData.animationContent || []);
    const [recommendedMovies, setRecommendedMovies] = useState<Movie[]>([]);
    const [recsLoading, setRecsLoading] = useState(false);

    useEffect(() => {
        loadContent();
    }, []);

    // Unified Recommendation fetch logic
    useEffect(() => {
        const fetchRecs = async () => {
            try {
                setRecsLoading(true);
                const res = await apiService.getRecommendations();
                setRecommendedMovies(res);
            } catch (error) {
                console.error("Failed to fetch recommendations", error);
                // Keep previous state or set to empty if we really failed
            } finally {
                setRecsLoading(false);
            }
        };

        fetchRecs();
    }, [isAuthenticated, watchHistory.length, favorites.length]);

    const loadContent = async () => {
        try {
            // STAGE 1: Hero Content - The core visual experience
            const heroData = await apiService.getMovies({
                content_type: 'movie',
                year_max: 2025,
                limit: 20,
                ordering: '-popularity'
            });

            // Set Stage 1 State
            const validHeroMovies = [
                ...heroData.results.filter(m => !!m.poster_url).slice(0, 10)
            ].sort(() => Math.random() - 0.5);

            setHeroMovies(validHeroMovies);

            // Immediately show Hero
            setLoading(false);

            // STAGE 2: Primary Horizontal Carousels
            const [
                newMovies2025,
                newSeries2025,
                seriesData
            ] = await Promise.all([
                apiService.getDiscover('new', 'movie', undefined, undefined, '2025'),
                apiService.getDiscover('new', 'tv', undefined, undefined, '2025'),
                apiService.getDiscover('popular', 'tv')
            ]);

            // Mix 2025 movies and TV shows 50-50
            const mixedNewReleases = [];
            const maxItems = Math.max(newMovies2025.length, newSeries2025.length);
            for (let i = 0; i < maxItems && mixedNewReleases.length < 20; i++) {
                if (i < newMovies2025.length) mixedNewReleases.push(newMovies2025[i]);
                if (i < newSeries2025.length) mixedNewReleases.push(newSeries2025[i]);
            }

            setNewReleases(mixedNewReleases);
            setPopularSeries(seriesData);

            // STAGE 3: Animation Content Only
            const animationContentData = await apiService.getDiscover(
                'discover',
                'movie',
                undefined,
                'kids',
                undefined,
                undefined,
                false
            );

            setAnimationContent(animationContentData);

            // Save to Context for persistent state during navigation
            setPageCacheData('home', {
                heroMovies: validHeroMovies,
                newReleases: mixedNewReleases,
                popularSeries: seriesData,
                animationContent: animationContentData
            });

        } catch (error) {
            console.error('Error loading home content:', error);
            setLoading(false);
        }
    };

    if (loading) {
        return (
            <div className="min-h-screen bg-dark-900 pb-20">
                <SkeletonHero />
                <div className="relative z-20 -mt-20 px-6 md:px-12">
                    <div className="flex flex-col md:flex-row gap-8">
                        <div className="flex-1 space-y-12 min-w-0">
                            <SkeletonCarousel title={true} />
                            <SkeletonCarousel title={true} />
                            <SkeletonCarousel title={true} />
                        </div>
                        <aside className="md:w-72 lg:w-80 shrink-0 hidden md:block">
                            <div className="bg-dark-800/40 backdrop-blur-md rounded-2xl border border-white/5 p-6 h-96 animate-pulse" />
                        </aside>
                    </div>
                </div>
            </div>
        );
    }

    return (
        <div className="min-h-screen bg-dark-900 pb-20">
            {/* Hero Slider */}
            {heroMovies.length > 0 && <HeroSlider movies={heroMovies} />}

            {/* Content Sections */}
            <div className="relative z-20 -mt-20 px-6 md:px-12">
                <div className="flex flex-col md:flex-row gap-8">
                    {/* Main Content (Carousels) */}
                    <div className="flex-1 space-y-12 min-w-0 order-2 md:order-1">
                        {/* Recommended for You */}
                        {recsLoading ? (
                            <SkeletonCarousel title={true} />
                        ) : recommendedMovies.length > 0 ? (
                            <MovieCarousel
                                title={isAuthenticated ? "✨ Recommended for You" : "🔥 Popular Picks"}
                                movies={recommendedMovies}
                            />
                        ) : null}

                        {/* New Releases */}
                        <MovieCarousel
                            title="New Releases"
                            movies={newReleases}
                            viewAllLink="/movies"
                        />

                        {/* Popular TV Shows */}
                        <MovieCarousel
                            title="Popular TV Shows"
                            movies={popularSeries}
                            viewAllLink="/tv-shows"
                        />

                        {/* Animation Section */}
                        {animationContent.length > 0 && (
                            <MovieCarousel
                                title="🎨 Animation"
                                movies={animationContent}
                                viewAllLink="/movies?genre=Animation"
                            />
                        )}


                    </div>

                    {/* Sidebar */}
                    <aside className="md:w-72 lg:w-80 shrink-0 order-1 md:order-2">
                        <ContinueWatchingSidebar />
                    </aside>
                </div>


            </div>
            {/* AI ChatBot */}
            <AIChatBot />
        </div>
    );
};
