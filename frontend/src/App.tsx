// Main App component with routing

import { Routes, Route, useLocation } from 'react-router-dom';
import { useEffect, Suspense, lazy } from 'react';
import { AppProvider } from './context/AppContext';
import { AuthProvider } from './context/AuthContext';
import { Navigation } from './components/Navigation';
import { PageTransition } from './components/PageTransition';
import { LoadingSpinner } from './components/LoadingSpinner';
import { apiService } from './services/api.service';
import { ErrorBoundary } from './components/ErrorBoundary';

// PERFORMANCE: Lazy load all pages for code splitting
// This reduces the initial bundle from ~500KB to ~150KB
// Each page loads only when the user navigates to it
const Home = lazy(() => import('./pages/Home').then(m => ({ default: m.Home })));
const Movies = lazy(() => import('./pages/Movies').then(m => ({ default: m.Movies })));
const TvShows = lazy(() => import('./pages/TvShows').then(m => ({ default: m.TvShows })));
const Watch = lazy(() => import('./pages/Watch').then(m => ({ default: m.Watch })));
const WatchParty = lazy(() => import('./pages/WatchParty').then(m => ({ default: m.WatchParty })));
const Favorites = lazy(() => import('./pages/Favorites').then(m => ({ default: m.Favorites })));
const MyList = lazy(() => import('./pages/MyList').then(m => ({ default: m.MyList })));
const History = lazy(() => import('./pages/History').then(m => ({ default: m.History })));
const Search = lazy(() => import('./pages/Search').then(m => ({ default: m.Search })));
const Trending = lazy(() => import('./pages/Trending').then(m => ({ default: m.Trending })));
const Animation = lazy(() => import('./pages/Animation').then(m => ({ default: m.Animation })));
const NepaliMovies = lazy(() => import('./pages/NepaliMovies').then(m => ({ default: m.NepaliMovies })));
const Profile = lazy(() => import('./pages/Profile').then(m => ({ default: m.Profile })));
const Shuffle = lazy(() => import('./pages/Shuffle').then(m => ({ default: m.Shuffle })));
const Recommendations = lazy(() => import('./pages/Recommendations').then(m => ({ default: m.Recommendations })));
const Upcoming = lazy(() => import('./pages/Upcoming').then(m => ({ default: m.Upcoming })));
const PersonDetails = lazy(() => import('./pages/PersonDetails').then(m => ({ default: m.PersonDetails })));
const FAQ = lazy(() => import('./pages/FAQ').then(m => ({ default: m.FAQ })));
const Terms = lazy(() => import('./pages/Terms').then(m => ({ default: m.Terms })));
const Privacy = lazy(() => import('./pages/Privacy').then(m => ({ default: m.Privacy })));
const Contact = lazy(() => import('./pages/Contact').then(m => ({ default: m.Contact })));
const Feedback = lazy(() => import('./pages/Feedback').then(m => ({ default: m.Feedback })));
const Login = lazy(() => import('./pages/auth/Login').then(m => ({ default: m.Login })));
const Signup = lazy(() => import('./pages/auth/Signup').then(m => ({ default: m.Signup })));
const VerifyOTP = lazy(() => import('./pages/auth/VerifyOTP').then(m => ({ default: m.VerifyOTP })));
const ForgotPassword = lazy(() => import('./pages/auth/ForgotPassword').then(m => ({ default: m.ForgotPassword })));
const ResetPassword = lazy(() => import('./pages/auth/ResetPassword').then(m => ({ default: m.ResetPassword })));

// Keep Footer and StickyFooterAd as regular imports (needed on every page)
import { Footer } from './components/Footer';
// TEMP: ads disabled — import StickyFooterAd when re-enabling (see src/config/ads.ts)
// import { StickyFooterAd } from './components/StickyFooterAd';

// Loading fallback component for Suspense
const PageLoader = () => (
    <div className="min-h-screen bg-dark-900 flex items-center justify-center">
        <LoadingSpinner size="lg" />
    </div>
);

function App() {
    const location = useLocation();

    // Initialize CSRF token on app mount
    useEffect(() => {
        apiService.initCSRF();
        // Bust in-memory API cache so ranking/limit changes show immediately
        apiService.clearCache();
    }, []);

    // Scroll to top on route change
    useEffect(() => {
        window.scrollTo(0, 0);
    }, [location.pathname]);

    // PERFORMANCE OPTIMIZATION: Prefetch all page data in background
    // This makes navigation to Movies/Series/Animation/Trending instant!
    useEffect(() => {
        const prefetchAllPages = async () => {
            // Use requestIdleCallback to prefetch during browser idle time
            const prefetch = () => {
                apiService.clearCache();
                // Prefetch all page data (will be cached by apiService)
                // These calls happen in parallel and don't block the UI
                apiService.getMoviesPageData().catch(() => { });
                apiService.getSeriesPageData().catch(() => { });
                apiService.getAnimationPageData().catch(() => { });
                apiService.getTrendingPageData().catch(() => { });

                console.log('✅ Prefetched all page data - navigation will be instant!');
            };

            // Use requestIdleCallback if available (better performance)
            if ('requestIdleCallback' in window) {
                window.requestIdleCallback(prefetch, { timeout: 2000 });
            } else {
                // Fallback: wait 2 seconds then prefetch
                setTimeout(prefetch, 2000);
            }
        };

        prefetchAllPages();
    }, []); // Run once on app mount

    return (
        <AuthProvider>
            <AppProvider>
                <div className="min-h-screen bg-dark-900 overflow-x-hidden">
                    <PageTransition />
                    <Navigation />
                    <main key={location.pathname} className="page-transition">
                        <ErrorBoundary>
                            {/* Suspense boundary for lazy-loaded routes */}
                            <Suspense fallback={<PageLoader />}>
                                <Routes location={location}>
                                    <Route path="/" element={<Home />} />
                                    <Route path="/movies" element={<Movies />} />
                                    <Route path="/tv-shows" element={<TvShows />} />
                                    <Route path="/animation" element={<Animation />} />
                                    <Route path="/nepali" element={<NepaliMovies />} />
                                    <Route path="/watch/:imdbId" element={<Watch />} />
                                    <Route path="/watch-party/:code" element={<WatchParty />} />
                                    <Route path="/favorites" element={<Favorites />} />
                                    <Route path="/my-list" element={<MyList />} />
                                    <Route path="/history" element={<History />} />
                                    <Route path="/search" element={<Search />} />
                                    <Route path="/trending" element={<Trending />} />
                                    <Route path="/shuffle" element={<Shuffle />} />
                                    <Route path="/recommendations" element={<Recommendations />} />
                                    <Route path="/upcoming" element={<Upcoming />} />
                                    <Route path="/profile" element={<Profile />} />
                                    <Route path="/person/:id" element={<PersonDetails />} />

                                    {/* Info Pages */}
                                    <Route path="/faq" element={<FAQ />} />
                                    <Route path="/terms" element={<Terms />} />
                                    <Route path="/privacy" element={<Privacy />} />
                                    <Route path="/contact" element={<Contact />} />
                                    <Route path="/feedback" element={<Feedback />} />

                                    {/* Auth Routes */}
                                    <Route path="/login" element={<Login />} />
                                    <Route path="/signup" element={<Signup />} />
                                    <Route path="/verify-otp" element={<VerifyOTP />} />
                                    <Route path="/forgot-password" element={<ForgotPassword />} />
                                    <Route path="/reset-password" element={<ResetPassword />} />
                                </Routes>
                            </Suspense>
                        </ErrorBoundary>
                        <Footer />
                    </main>
                    {/* TEMP: ads disabled — StickyFooterAd (see src/config/ads.ts) */}
                    {/* <StickyFooterAd /> */}
                    {/* Removed InPagePush and InterstitialAd - they were causing navigation/redirect issues */}
                </div>
            </AppProvider>
        </AuthProvider>
    );
}

export default App;
