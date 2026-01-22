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
        // Only run in production environment
        if (window.location.hostname === 'localhost') return;

        // Configuration from TrafficStars
        const config = {
            spot: "270003938d694bc590641b86cac2667e",
            countdown: 5,
            countClicks: 1,
            cookieExpires: 1
        };

        // Function to initialize the ad
        const initAd = () => {
            if (typeof window.InterstitialTsAd === 'function') {
                try {
                    window.InterstitialTsAd(config);
                } catch (err) {
                    console.error("Interstitial Ad Init Error:", err);
                }
            }
        };

        // Load CSS
        if (!document.getElementById('ts-interstitial-css')) {
            const link = document.createElement('link');
            link.id = 'ts-interstitial-css';
            link.rel = 'stylesheet';
            link.href = '//cdn.runative-syndicate.com/sdk/v1/interstitial.ts.css';
            document.head.appendChild(link);
        }

        // Load JS
        if (!document.getElementById('ts-interstitial-js')) {
            const script = document.createElement('script');
            script.id = 'ts-interstitial-js';
            script.src = '//cdn.runative-syndicate.com/sdk/v1/interstitial.ts.js';
            script.async = true;
            script.onload = initAd;
            document.body.appendChild(script);
        } else {
            // Script already exists, just re-init if needed
            // NOTE: Interstitial scripts usually handle their own frequency via cookies
            initAd();
        }

    }, [location.pathname]); // Re-run/re-check on location change if necessary

    return null; // This component doesn't render anything visible directly
};
