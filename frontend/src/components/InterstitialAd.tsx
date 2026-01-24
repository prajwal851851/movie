import React, { useEffect, useRef } from 'react';
import { useLocation } from 'react-router-dom';

/**
 * InterstitialAd Component
 * High-revenue full-page ad format
 * Implemented as a React component to prevent navigation conflicts with Single Page Application routing.
 */
declare global {
    interface Window {
        InterstitialTsAd?: (config: any) => void;
    }
}

export const InterstitialAd: React.FC = () => {
    const location = useLocation();
    const hasTriggered = useRef(false);
    const adShownCount = useRef(0);

    useEffect(() => {
        // TEMPORARILY DISABLED: Ad was blocking navigation and interrupting users watching movies
        // TODO: Implement better popunder solution that doesn't interfere with navigation
        console.log("🚫 Interstitial Ad: Temporarily disabled for UX improvements");
        return;

        const isLocal = window.location.hostname === 'localhost';
        const isTestMode = new URLSearchParams(window.location.search).get('test_ad') === 'true';

        // Only skip local if NOT in test mode
        if (isLocal && !isTestMode) {
            console.log("ℹ️ Interstitial Ad: Skipping on localhost (Use ?test_ad=true to force test)");
            return;
        }

        // CRITICAL UX FIX: Don't trigger ads on watch page!
        // Users are watching content - interrupting them is terrible UX
        if (location.pathname.startsWith('/watch')) {
            console.log("🚫 Interstitial Ad: Disabled on watch page for better UX");
            return;
        }

        // Only trigger on browse pages (home, movies, series, etc.)
        const allowedPages = ['/', '/movies', '/tv-shows', '/trending', '/kids', '/search', '/shuffle', '/nepali'];
        const isAllowedPage = allowedPages.some(page => location.pathname === page || location.pathname.startsWith(page));

        if (!isAllowedPage) {
            console.log("🚫 Interstitial Ad: Not triggering on this page");
            return;
        }

        console.log("🚀 Interstitial Ad: Initializing...");

        // Configuration from TrafficStars
        const config = {
            spot: "270003938d694bc590641b86cac2667e",
            countdown: 5,
            cookieExpires: isTestMode ? 0 : 1 // Force show every time if in test mode
        };

        // Function to initialize the ad
        const initAd = () => {
            if (typeof window.InterstitialTsAd === 'function') {
                try {
                    console.log("✅ Interstitial Ad: Calling InterstitialTsAd with spot", config.spot);

                    // Save current URL before ad triggers
                    const currentPath = window.location.pathname + window.location.search;

                    window.InterstitialTsAd(config);

                    // Prevent any navigation caused by the ad
                    setTimeout(() => {
                        if (window.location.pathname !== currentPath.split('?')[0]) {
                            console.log("🔄 Interstitial Ad: Restoring original URL after ad trigger");
                            window.history.pushState({}, '', currentPath);
                        }
                    }, 100);

                } catch (err) {
                    console.error("❌ Interstitial Ad Init Error:", err);
                }
            } else {
                console.warn("⚠️ Interstitial Ad: InterstitialTsAd function not found on window yet");
            }
        };

        // Handle Click Trigger (Many browsers block Interstitials that trigger without a click)
        const handleClick = (e: MouseEvent) => {
            // Don't trigger if already shown recently
            if (hasTriggered.current && adShownCount.current > 0) {
                console.log("🚫 Interstitial Ad: Already triggered recently, skipping");
                return;
            }

            // Check if this is a navigation click (link or movie card)
            const target = e.target as HTMLElement;
            const isNavigationClick = target.closest('a') || target.closest('[data-movie-card]') || target.closest('.movie-card');

            console.log("🖱️ Interstitial Ad: User click detected, attempting to trigger...");

            // IMPORTANT: For navigation clicks, delay ad trigger by 100ms to let navigation start first
            // This ensures user reaches their destination before ad opens
            const triggerDelay = isNavigationClick ? 100 : 0;

            setTimeout(() => {
                initAd();
            }, triggerDelay);

            hasTriggered.current = true;
            adShownCount.current++;

            // Reset after 30 seconds to allow another ad
            setTimeout(() => {
                hasTriggered.current = false;
            }, 30000);

            // Remove listener after first attempt to avoid spam
            document.removeEventListener('click', handleClick, true);
        };

        // Load CSS
        if (!document.getElementById('ts-interstitial-css')) {
            const link = document.createElement('link');
            link.id = 'ts-interstitial-css';
            link.rel = 'stylesheet';
            link.href = 'https://cdn.runative-syndicate.com/sdk/v1/interstitial.ts.css';
            document.head.appendChild(link);
        }

        // Load JS
        if (!document.getElementById('ts-interstitial-js')) {
            const script = document.createElement('script');
            script.id = 'ts-interstitial-js';
            script.src = 'https://cdn.runative-syndicate.com/sdk/v1/interstitial.ts.js';
            script.async = true;
            script.onload = () => {
                console.log("📄 Interstitial Ad: Script loaded successfully");

                // Don't auto-trigger, only on click
                // Add click listener with capture=true to intercept before other handlers
                document.addEventListener('click', handleClick, true);
            };
            script.onerror = () => {
                console.error("❌ Interstitial Ad: Failed to load script. AdBlocker?");
            };
            document.body.appendChild(script);
        } else {
            // Script already loaded, just add listener
            document.addEventListener('click', handleClick, true);
        }

        return () => {
            document.removeEventListener('click', handleClick, true);
        };

    }, [location.pathname]);

    return null; // This component doesn't render anything visible directly
};
