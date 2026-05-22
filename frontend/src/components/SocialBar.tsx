import React, { useEffect, useRef } from 'react';
import { ADS_TEMPORARILY_DISABLED } from '../config/ads';

/**
 * SocialBar Component
 * Notification-style high-engagement ad format
 */
export const SocialBar: React.FC = () => {
    // TEMP: ads disabled — remove when re-enabling (see src/config/ads.ts)
    if (ADS_TEMPORARILY_DISABLED) return null;

    const bannerRef = useRef<HTMLDivElement>(null);
    const isLocal = window.location.hostname === 'localhost';

    // Using current active spot as fallback
    const spotId = "76dd0e57bb1142a28b4018d6f819315a";

    useEffect(() => {
        const isTestMode = new URLSearchParams(window.location.search).get('test_ad') === 'true';

        if (isLocal && !isTestMode) {
            console.log("ℹ️ Social Bar: Skipping on localhost (Use ?test_ad=true to force test)");
            return;
        }

        console.log("🚀 Social Bar: Initializing...");

        const script = document.createElement('script');
        script.type = 'text/javascript';
        script.src = `https://cdn.tsyndicate.com/sdk/v1/n.js`;
        script.setAttribute('data-ts-spot', spotId);
        script.setAttribute('data-ts-type', 'social-bar'); // Specific format trigger
        script.async = true;
        script.defer = true;

        script.onload = () => console.log("✅ Social Bar: Script loaded");
        script.onerror = () => console.error("❌ Social Bar: Failed to load script");

        document.head.appendChild(script);

        return () => {
            if (document.head.contains(script)) {
                document.head.removeChild(script);
            }
        };
    }, [spotId, isLocal]);

    return (
        <div ref={bannerRef} className="social-bar-container" />
    );
};
