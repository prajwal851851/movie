// Home page - Hero section + multiple carousels

import React, { useState, useEffect } from 'react';
import { HeroSlider } from '../components/HeroSlider';
import { MovieCarousel } from '../components/MovieCarousel';
import { ContinueWatchingSidebar } from '../components/ContinueWatchingSidebar';
import { SkeletonHero, SkeletonCarousel } from '../components/LoadingSpinner';
import { apiService } from '../services/api.service';
import { useAuth } from '../context/AuthContext';
import { useApp } from '../context/AppContext';
import { SEOMeta } from '../components/SEOMeta';
import { AdBanner } from '../components/AdBanner';
import { SocialBar } from '../components/SocialBar';
import type { Movie } from '../types';

export const Home: React.FC = () => {
    const { isAuthenticated } = useAuth();
    const { watchHistory, favorites, myList, pageCache, setPageCacheData } = useApp();
    const homeData = pageCache['home_v13'] || {};

    const [loading, setLoading] = useState(!pageCache['home_v13']);
    const [heroMovies, setHeroMovies] = useState<Movie[]>(homeData.heroMovies || []);
    const [newReleases, setNewReleases] = useState<Movie[]>(homeData.newReleases || []);
    const [animationContent, setAnimationContent] = useState<Movie[]>(homeData.animationContent || []);
    const [trendingContent, setTrendingContent] = useState<Movie[]>(homeData.trendingContent || []);
    const [popularPicks, setPopularPicks] = useState<Movie[]>(homeData.popularPicks || []);
    const [hollywoodMovies, setHollywoodMovies] = useState<Movie[]>(homeData.hollywoodMovies || []);
    const [bollywoodMovies, setBollywoodMovies] = useState<Movie[]>(homeData.bollywoodMovies || []);
    const [allTimePopular, setAllTimePopular] = useState<Movie[]>(homeData.allTimePopular || []);
    const [allTimeBestTv, setAllTimeBestTv] = useState<Movie[]>(homeData.allTimeBestTv || []);
    const [recommendedMovies, setRecommendedMovies] = useState<Movie[]>([]);
    const [recsLoading, setRecsLoading] = useState(false);

    useEffect(() => {
        loadContent();
    }, []);

    // Unified Recommendation fetch logic (guests get the rotating Popular Picks section instead)
    useEffect(() => {
        if (!isAuthenticated) return;
        const fetchRecs = async () => {
            try {
                setRecsLoading(true);
                const res = await apiService.getRecommendations(undefined, undefined, isAuthenticated);
                setRecommendedMovies(res);
            } catch (error) {
                console.error("Failed to fetch recommendations", error);
                // Keep previous state or set to empty if we really failed
            } finally {
                setRecsLoading(false);
            }
        };

        fetchRecs();
    }, [isAuthenticated, watchHistory.length, favorites.length, myList.length]);

    const loadContent = async () => {
        try {
            // OPTIMIZED: Single API call instead of 5 separate calls
            const homeData = await apiService.getHomeData();

            // Set all state at once
            setHeroMovies(homeData.hero || []);
            setNewReleases(homeData.new_releases || []);
            setAnimationContent(homeData.animation || []);
            setTrendingContent(homeData.trending || []);
            setPopularPicks(homeData.popular_picks || []);
            setHollywoodMovies(homeData.hollywood || []);
            setBollywoodMovies(homeData.bollywood || []);
            setAllTimePopular(homeData.all_time_popular || []);
            setAllTimeBestTv(homeData.all_time_best_tv || []);

            // Immediately show content
            setLoading(false);

            // Save to Context for persistent state during navigation
            setPageCacheData('home_v13', {
                heroMovies: homeData.hero,
                newReleases: homeData.new_releases,
                animationContent: homeData.animation,
                trendingContent: homeData.trending,
                popularPicks: homeData.popular_picks,
                hollywoodMovies: homeData.hollywood,
                bollywoodMovies: homeData.bollywood,
                allTimePopular: homeData.all_time_popular,
                allTimeBestTv: homeData.all_time_best_tv,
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

    const hasAnyContent =
        heroMovies.length > 0 ||
        newReleases.length > 0 ||
        hollywoodMovies.length > 0 ||
        bollywoodMovies.length > 0 ||
        trendingContent.length > 0 ||
        recommendedMovies.length > 0;

    if (!hasAnyContent) {
        return (
            <div className="min-h-screen bg-dark-900 pb-20 flex flex-col items-center justify-center px-6 text-center">
                <SEOMeta
                    title="StreamMux"
                    description="Watch free movies and TV shows online in HD."
                />
                <h1 className="text-2xl md:text-3xl font-bold text-white mb-3">No content loaded yet</h1>
                <p className="text-dark-300 max-w-md mb-6">
                    The app could not load movies from the API. Make sure the Django server is running on port 8001,
                    then refresh. If you are setting up locally, connect your database or run the content scraper.
                </p>
                <button
                    type="button"
                    onClick={() => loadContent()}
                    className="btn-primary"
                >
                    Retry
                </button>
            </div>
        );
    }

    return (
        <div className="min-h-screen bg-dark-900 pb-20">
            <SEOMeta
                title="Watch Free Movies & TV Shows Online HD - USA, UK, CA"
                description="StreamMux - The best free streaming site to watch movies and TV shows online in HD. Safe for USA, UK, Canada viewers. No signup, no credit card. Updated daily 2026."
                keywords="watch movies free online USA, free streaming 2026, watch TV shows free HD USA UK Canada, no signup streaming, safe movie site"
                canonicalUrl="https://streammux.digital"
            />
            {/* Hero Slider */}
            {heroMovies.length > 0 && <HeroSlider movies={heroMovies} />}

            {/* Engagement Ad Overlay */}
            <SocialBar />

            {/* Content Sections */}
            <div className="relative z-20 -mt-20 px-6 md:px-12">
                <div className="flex flex-col md:flex-row gap-8">
                    {/* Main Content (Carousels) */}
                    <div className="flex-1 space-y-12 min-w-0 order-2 md:order-1">
                        {/* 1. Hollywood Hits */}
                        {hollywoodMovies.length > 0 && (
                            <MovieCarousel
                                title="Hollywood Hits"
                                movies={hollywoodMovies}
                                viewAllLink="/movies?genre=Hollywood"
                            />
                        )}

                         {/* New Releases */}
                        <MovieCarousel
                            title="New Releases"
                            movies={newReleases}
                            viewAllLink="/movies"
                        />

                        {/* 3. Recommended for You (signed in) / Popular Picks (guests) */}
                        {isAuthenticated ? (
                            recsLoading ? (
                                <SkeletonCarousel title={true} />
                            ) : (
                                <MovieCarousel
                                    title="Recommended for You"
                                    movies={
                                        recommendedMovies.length > 0
                                            ? recommendedMovies
                                            : popularPicks
                                    }
                                />
                            )
                        ) : (
                            popularPicks.length > 0 && (
                                <MovieCarousel title="Popular Picks" movies={popularPicks} />
                            )
                        )}

                        {/* Bollywood Cinema */}
                        {bollywoodMovies.length > 0 && (
                            <MovieCarousel
                                title="Bollywood Cinema"
                                movies={bollywoodMovies}
                                viewAllLink="/movies?genre=Bollywood"
                            />
                        )}

                        {/* Trending Now */}
                        {trendingContent.length > 0 && (
                            <MovieCarousel
                                title="Trending Now"
                                movies={trendingContent}
                                viewAllLink="/trending"
                            />
                        )}

                        {/* All Time Most Popular (movies) */}
                        {allTimePopular.length > 0 && (
                            <MovieCarousel
                                title="All Time Best Movies"
                                movies={allTimePopular}
                                viewAllLink="/movies"
                            />
                        )}

                        {/* All Time Best TV Shows */}
                        {allTimeBestTv.length > 0 && (
                            <MovieCarousel
                                title="All Time Best TV Shows"
                                movies={allTimeBestTv}
                                viewAllLink="/tv-shows"
                            />
                        )}

                        {/* Animation Section */}
                        {animationContent.length > 0 && (
                            <MovieCarousel
                                title="Animation"
                                movies={animationContent}
                                viewAllLink="/movies?genre=Animation"
                            />
                        )}


                    </div>

                    {/* Sidebar */}
                    <aside className="md:w-72 lg:w-80 shrink-0 order-1 md:order-2 space-y-8">
                        {/* Sidebar Banner Ad */}
                        <div className="animate-fade-in flex flex-col items-center p-4 bg-dark-800/20 rounded-2xl border border-white/5">
                            <div className="text-[10px] text-dark-400 uppercase tracking-widest mb-2 font-bold font-sans">Sponsored</div>
                            <AdBanner spot="a179ab2096c04f398466853e958bd24" desktopSpot="76dd0e57bb1142a28b4018d6f819315a" width="300" height="250" />
                        </div>

                        <ContinueWatchingSidebar />
                    </aside>
                </div>


            </div>
        </div>
    );
};
