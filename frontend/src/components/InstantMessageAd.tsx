import React, { useEffect } from 'react';
import { ADS_TEMPORARILY_DISABLED } from '../config/ads';

interface InstantMessageAdProps {
    spot: string; // The hash for Instant Message / Slider
    className?: string;
}

export const InstantMessageAd: React.FC<InstantMessageAdProps> = ({ spot, className = '' }) => {
    useEffect(() => {
        // TEMP: ads disabled (see src/config/ads.ts)
        if (ADS_TEMPORARILY_DISABLED) return;

        // Load the In-Page Push SDK
        const sdkScript = document.createElement('script');
        sdkScript.src = 'https://cdn.runative-syndicate.com/sdk/v1/inpage.push.js';
        sdkScript.async = true;
        document.head.appendChild(sdkScript);

        sdkScript.onload = () => {
            // Initialize the Ad once SDK is loaded
            if ((window as any).RnInPagePush) {
                (window as any).RnInPagePush({
                    spot: spot,
                    cookieExpires: 5,
                    verticalPosition: "bottom",
                });
            }
        };

        return () => {
            if (document.head.contains(sdkScript)) {
                document.head.removeChild(sdkScript);
            }
        };
    }, [spot]);

    return (
        <div className={`hidden ${className}`} data-spot={spot} />
    );
};
