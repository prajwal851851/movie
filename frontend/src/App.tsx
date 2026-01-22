// Main App component with routing

import { Routes, Route, useLocation } from 'react-router-dom';
import { useEffect } from 'react';
import { AppProvider } from './context/AppContext';
import { AuthProvider } from './context/AuthContext';
import { Navigation } from './components/Navigation';
import { PageTransition } from './components/PageTransition';
import { apiService } from './services/api.service';
import { Home } from './pages/Home';
import { Movies } from './pages/Movies';
import { TvShows } from './pages/TvShows';
import { Watch } from './pages/Watch';
import { WatchParty } from './pages/WatchParty';
import { Favorites } from './pages/Favorites';
import { MyList } from './pages/MyList';
import { History } from './pages/History';
import { Search } from './pages/Search';
import { Trending } from './pages/Trending';
import { Kids } from './pages/Kids';
import { NepaliMovies } from './pages/NepaliMovies';
import { Profile } from './pages/Profile';
import { Shuffle } from './pages/Shuffle';
import { Upcoming } from './pages/Upcoming';
import { PersonDetails } from './pages/PersonDetails';
import { FAQ } from './pages/FAQ';
import { Terms } from './pages/Terms';
import { Privacy } from './pages/Privacy';
import { Contact } from './pages/Contact';
import { Login } from './pages/auth/Login';
import { Signup } from './pages/auth/Signup';
import { VerifyOTP } from './pages/auth/VerifyOTP';
import { ForgotPassword } from './pages/auth/ForgotPassword';
import { ResetPassword } from './pages/auth/ResetPassword';
import { Footer } from './components/Footer';
import { StickyFooterAd } from './components/StickyFooterAd';
import { InstantMessageAd } from './components/InstantMessageAd';
import { InterstitialAd } from './components/InterstitialAd';

function App() {
    const location = useLocation();

    // Initialize CSRF token on app mount
    useEffect(() => {
        apiService.initCSRF();
    }, []);

    // Scroll to top on route change
    useEffect(() => {
        window.scrollTo(0, 0);
    }, [location.pathname]);

    // PERFORMANCE OPTIMIZATION: Prefetch all page data in background
    // This makes navigation to Movies/Series/Kids/Trending instant!
    useEffect(() => {
        const prefetchAllPages = async () => {
            // Use requestIdleCallback to prefetch during browser idle time
            const prefetch = () => {
                // Prefetch all page data (will be cached by apiService)
                // These calls happen in parallel and don't block the UI
                apiService.getMoviesPageData().catch(() => { });
                apiService.getSeriesPageData().catch(() => { });
                apiService.getKidsPageData().catch(() => { });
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
                        <Routes location={location}>
                            <Route path="/" element={<Home />} />
                            <Route path="/movies" element={<Movies />} />
                            <Route path="/tv-shows" element={<TvShows />} />
                            <Route path="/kids" element={<Kids />} />
                            <Route path="/nepali" element={<NepaliMovies />} />
                            <Route path="/watch/:imdbId" element={<Watch />} />
                            <Route path="/watch-party/:code" element={<WatchParty />} />
                            <Route path="/favorites" element={<Favorites />} />
                            <Route path="/my-list" element={<MyList />} />
                            <Route path="/history" element={<History />} />
                            <Route path="/search" element={<Search />} />
                            <Route path="/trending" element={<Trending />} />
                            <Route path="/shuffle" element={<Shuffle />} />
                            <Route path="/upcoming" element={<Upcoming />} />
                            <Route path="/profile" element={<Profile />} />
                            <Route path="/person/:id" element={<PersonDetails />} />

                            {/* Info Pages */}
                            <Route path="/faq" element={<FAQ />} />
                            <Route path="/terms" element={<Terms />} />
                            <Route path="/privacy" element={<Privacy />} />
                            <Route path="/contact" element={<Contact />} />

                            {/* Auth Routes */}
                            <Route path="/login" element={<Login />} />
                            <Route path="/signup" element={<Signup />} />
                            <Route path="/verify-otp" element={<VerifyOTP />} />
                            <Route path="/forgot-password" element={<ForgotPassword />} />
                            <Route path="/reset-password" element={<ResetPassword />} />
                        </Routes>
                        <Footer />
                    </main>
                    <StickyFooterAd />
                    {/* High-Revenue Ad Formats */}
                    <InstantMessageAd spot="ee0315e42ff04adfa457ade8a71e5bd9" />
                    <InterstitialAd />
                </div>
            </AppProvider>
        </AuthProvider>
    );
}

export default App;
