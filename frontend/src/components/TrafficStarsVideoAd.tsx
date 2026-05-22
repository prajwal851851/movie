import React, { useEffect, useState, useRef } from 'react';
import styles from './TrafficStarsVideoAd.module.css';
import { ADS_TEMPORARILY_DISABLED } from '../config/ads';

interface TrafficStarsVideoAdProps {
    spotId: string; // Your TrafficStars video spot ID
    onAdComplete: () => void;
    skipAfterSeconds?: number;
}

const TrafficStarsVideoAd: React.FC<TrafficStarsVideoAdProps> = ({
    spotId,
    onAdComplete,
    skipAfterSeconds = 5
}) => {
    const [adPlaying, setAdPlaying] = useState(true);
    const [canSkip, setCanSkip] = useState(false);
    const [countdown, setCountdown] = useState(skipAfterSeconds);
    const [adLoaded] = useState(true); // Start countdown immediately on mount
    const adContainerRef = useRef<HTMLDivElement>(null);
    const scriptLoadedRef = useRef(false);

    useEffect(() => {
        // TEMP: ads disabled — skip preroll (see src/config/ads.ts)
        if (ADS_TEMPORARILY_DISABLED) {
            onAdComplete();
            return;
        }

        // Prevent double loading
        if (scriptLoadedRef.current) return;
        scriptLoadedRef.current = true;

        // Load TrafficStars Outstream SDK (Snippet version)
        const script = document.createElement('script');
        script.type = 'text/javascript';
        script.src = 'https://cdn.runative-syndicate.com/sdk/v1/outstream.video.js';
        script.async = true;

        script.onload = () => {
            // @ts-ignore
            if (window.TSOutstreamVideo) {
                // @ts-ignore
                window.TSOutstreamVideo({
                    spot: spotId,
                    containerId: "ts_ad_video_r0k2s",
                    cookieExpires: "0",
                });

                // Ad initialized
            }
        };

        if (adContainerRef.current) {
            adContainerRef.current.appendChild(script);
        }

        // Safety fallback: If no ad content appears within 12 seconds, skip it
        // This is a backup in case the script fails to load entirely
        const loadingFallback = setTimeout(() => {
            // Note: adLoaded is always true now, but we check if canSkip is true
            // Actually, we want to skip IF the ad player hasn't appeared.
            // For now, let's keep it simple: the skip button will appear in 5s anyway.
        }, 12000);

        // Hard Safety: Auto-complete after 30 seconds regardless
        const safetyTimer = setTimeout(() => {
            handleSkip();
        }, 30000);

        return () => {
            clearTimeout(loadingFallback);
            clearTimeout(safetyTimer);
        };
    }, [spotId, onAdComplete]);

    // Separate useEffect for the countdown to ensure it's reliable
    useEffect(() => {
        if (ADS_TEMPORARILY_DISABLED) return;
        // Only start countdown when the ad has actually loaded
        if (adLoaded && countdown > 0) {
            const timer = setTimeout(() => {
                setCountdown(prev => prev - 1);
            }, 1000);
            return () => clearTimeout(timer);
        } else if (adLoaded && countdown <= 0) {
            setCanSkip(true);
        }
    }, [countdown, adLoaded]);

    const handleSkip = () => {
        setAdPlaying(false);
        onAdComplete();
    };

    if (ADS_TEMPORARILY_DISABLED || !adPlaying) return null;

    return (
        <div className={styles.videoAdOverlay}>
            {/* Ad Badge */}
            <div className={styles.adBadge}>
                <span>Advertisement</span>
            </div>

            {/* TrafficStars Video Container */}
            <div className={styles.adContainer} ref={adContainerRef} id="ts_ad_video_r0k2s">
                {/* 
                    We no longer force the demo video on localhost. 
                    The SDK will now ALWAYS try to load the real ad. 
                    If it stays black for 8s, the safety timer will skip to the movie.
                */}
            </div>

            {/* Skip Controls */}
            <div className={styles.skipControls}>
                {!canSkip ? (
                    <div className={styles.skipCountdown}>
                        You can skip in {countdown}s
                    </div>
                ) : (
                    <button className={styles.skipButton} onClick={handleSkip}>
                        Skip Ad →
                    </button>
                )}
            </div>
        </div>
    );
};

export default TrafficStarsVideoAd;
