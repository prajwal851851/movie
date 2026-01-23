import React, { useEffect } from 'react';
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

    useEffect(() => {
        const isLocal = window.location.hostname === 'localhost';
        const isTestMode = new URLSearchParams(window.location.search).get('test_ad') === 'true';

        // Only skip local if NOT in test mode
        if (isLocal && !isTestMode) {
            console.log("ℹ️ Interstitial Ad: Skipping on localhost (Use ?test_ad=true to force test)");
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
                    window.InterstitialTsAd(config);
                } catch (err) {
                    console.error("❌ Interstitial Ad Init Error:", err);
                }
            } else {
                console.warn("⚠️ Interstitial Ad: InterstitialTsAd function not found on window yet");
            }
        };

        // Handle Click Trigger (Many browsers block Interstitials that trigger without a click)
        const handleClick = () => {
            console.log("🖱️ Interstitial Ad: User click detected, attempting to trigger...");
            initAd();
            // Remove listener after first attempt to avoid spam
            document.removeEventListener('click', handleClick);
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
                initAd();
                // Add click listener just in case it didn't show
                document.addEventListener('click', handleClick);
            };
            script.onerror = () => {
                console.error("❌ Interstitial Ad: Failed to load script. AdBlocker?");
            };
            document.body.appendChild(script);
        } else {
            initAd();
            document.addEventListener('click', handleClick);
        }

        return () => {
            document.removeEventListener('click', handleClick);
        };

    }, [location.pathname]);

    return null; // This component doesn't render anything visible directly
};
