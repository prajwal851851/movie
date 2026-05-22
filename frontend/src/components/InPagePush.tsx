import React, { useEffect } from 'react';
import { ADS_TEMPORARILY_DISABLED } from '../config/ads';

interface InPagePushProps {
    spot?: string;
}

/**
 * InPagePush Component (formerly Social Bar)
 * High-engagement notification-style ad format
 */
export const InPagePush: React.FC<InPagePushProps> = ({ spot = "ee0315e42ff04adfa457ade8a71e5bd9" }) => {
    const isLocal = window.location.hostname === 'localhost';
    const isTestMode = new URLSearchParams(window.location.search).get('test_ad') === 'true';

    useEffect(() => {
        // TEMP: ads disabled (see src/config/ads.ts)
        if (ADS_TEMPORARILY_DISABLED) return;

        // CRITICAL UX: Never show ads on watch page - users are watching content!
        if (window.location.pathname.startsWith('/watch')) {
            console.log("🚫 In-Page Push: Disabled on watch page for UX");
            return;
        }

        if (isLocal && !isTestMode) {
            console.log("ℹ️ In-Page Push: Skipping on localhost (Use ?test_ad=true to force test)");
            return;
        }

        console.log("🚀 In-Page Push: Initializing with spot", spot);

        const script = document.createElement('script');
        script.type = 'text/javascript';
        script.src = `https://cdn.runative-syndicate.com/sdk/v1/inpage.push.js`;
        script.async = true;

        script.onload = () => {
            console.log("✅ In-Page Push: SDK Loaded");
            if ((window as any).RnInPagePush) {
                try {
                    (window as any).RnInPagePush({
                        spot: spot,
                        cookieExpires: isTestMode ? 0 : 5,
                        verticalPosition: "bottom",
                    });
                    console.log("✅ In-Page Push: Initialized successfully");
                } catch (err) {
                    console.error("❌ In-Page Push: Init Error", err);
                }
            }
        };

        script.onerror = () => console.error("❌ In-Page Push: Failed to load SDK. Check for AdBlockers.");

        document.head.appendChild(script);

        return () => {
            if (document.head.contains(script)) {
                document.head.removeChild(script);
            }
        };
    }, [spot, isLocal, isTestMode]);

    return null;
};
