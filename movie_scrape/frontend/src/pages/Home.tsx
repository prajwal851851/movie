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
    const [stage2Loading, setStage2Loading] = useState(!pageCache['home']);
    const [stage3Loading, setStage3Loading] = useState(!pageCache['home']);
    const [heroMovies, setHeroMovies] = useState<Movie[]>(homeData.heroMovies || []);
    const [trendingMovies, setTrendingMovies] = useState<Movie[]>(homeData.trendingMovies || []);
    const [newReleases, setNewReleases] = useState<Movie[]>(homeData.newReleases || []);
    const [popularMovies, setPopularMovies] = useState<Movie[]>(homeData.popularMovies || []);
    const [popularSeries, setPopularSeries] = useState<Movie[]>(homeData.popularSeries || []);
    const [kidsMovies, setKidsMovies] = useState<Movie[]>(homeData.kidsMovies || []);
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
            // STAGE 1: Ultra-Fast Content (Hero + Trending) - The core visual experience
            const [
                heroData,
                trendingData
            ] = await Promise.all([
                apiService.getMovies({ content_type: 'movie', year_max: 2025, limit: 20, ordering: '-popularity' }),
                apiService.getDiscover('trending')
            ]);

            // Set Stage 1 State
            const validHeroMovies = [
                ...heroData.results.filter(m => !!m.poster_url).slice(0, 10)
            ].sort(() => Math.random() - 0.5);

            setHeroMovies(validHeroMovies);
            setTrendingMovies(trendingData);

            // Immediately show Hero and Trending
            setLoading(false);

            // STAGE 2: Primary Horizontal Carousels
            const [
                newReleasesData,
                seriesData,
                popularMoviesData
            ] = await Promise.all([
                apiService.getDiscover('new', 'movie'),
                apiService.getDiscover('popular', 'tv'),
                apiService.getDiscover('popular', 'movie')
            ]);

            setNewReleases(newReleasesData);
            setPopularSeries(seriesData);
            setPopularMovies(popularMoviesData);
            setStage2Loading(false);

            // STAGE 3: Specialized Content (Kids, Animation)
            const [
                kidsData,
                animationContentData
            ] = await Promise.all([
                apiService.getDiscover('popular', 'movie', undefined, 'kids', undefined, undefined, false),
                apiService.getDiscover('discover', 'movie', undefined, 'kids', undefined, undefined, false)
            ]);

            setKidsMovies(kidsData);
            setAnimationContent(animationContentData);
            setStage3Loading(false);

            // Save to Context for persistent state during navigation
            setPageCacheData('home', {
                heroMovies: validHeroMovies,
                trendingMovies: trendingData,
                newReleases: newReleasesData,
                popularMovies: popularMoviesData,
                popularSeries: seriesData,
                kidsMovies: kidsData,
                animationContent: animationContentData
            });

        } catch (error) {
            console.error('Error loading home content:', error);
            setLoading(false);
            setStage2Loading(false);
            setStage3Loading(false);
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

                        {/* Trending Now */}
                        <MovieCarousel
                            title="Trending Now"
                            movies={trendingMovies}
                            viewAllLink="/trending"
                        />

                        {/* Popular TV Shows */}
                        <MovieCarousel
                            title="Popular TV Shows"
                            movies={popularSeries}
                            viewAllLink="/tv-shows"
                        />
                    </div>

                    {/* Sidebar */}
                    <aside className="md:w-72 lg:w-80 shrink-0 order-1 md:order-2">
                        <ContinueWatchingSidebar />
                    </aside>
                </div>

                {/* Full Width Sections - Filling vacant space below sidebar */}
                <div className="mt-12 space-y-12">
                    {/* Popular Movies */}
                    <MovieCarousel
                        title="Popular Movies"
                        movies={popularMovies}
                        viewAllLink="/movies"
                    />

                    {/* Kids Choice Section */}
                    {kidsMovies.length > 0 && (
                        <MovieCarousel
                            title="🧸 Kids Choice"
                            movies={kidsMovies}
                            viewAllLink="/kids"
                        />
                    )}

                    {/* Animation Section */}
                    {animationContent.length > 0 && (
                        <MovieCarousel
                            title="🎨 Animation"
                            movies={animationContent}
                            viewAllLink="/movies?genre=Animation"
                        />
                    )}
                </div>
            </div>
            {/* AI ChatBot */}
            <AIChatBot />
        </div>
    );
};
