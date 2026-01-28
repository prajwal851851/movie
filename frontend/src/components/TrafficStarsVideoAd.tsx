import React, { useEffect, useState, useRef } from 'react';
import styles from './TrafficStarsVideoAd.module.css';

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
    const [isLocalhost, setIsLocalhost] = useState(false);
    const adContainerRef = useRef<HTMLDivElement>(null);
    const scriptLoadedRef = useRef(false);

    useEffect(() => {
        const localhost = window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1';
        setIsLocalhost(localhost);

        // Prevent double loading
        if (scriptLoadedRef.current) return;
        scriptLoadedRef.current = true;

        // Load TrafficStars video ad script
        const script = document.createElement('script');
        script.type = 'text/javascript';
        script.src = 'https://cdn.runative-syndicate.com/sdk/v1/v.js';
        script.setAttribute('data-ts-spot', spotId);
        script.setAttribute('data-ts-preroll', 'true');
        script.async = true;
        script.defer = true;

        if (adContainerRef.current) {
            adContainerRef.current.appendChild(script);
        }

        // Safety fallback: If no ad content appears within 8 seconds in production, skip it
        // This prevents users from being stuck on a black screen if the TrafficStars fill rate is 0
        const loadingFallback = setTimeout(() => {
            if (!localhost) {
                console.log("⚠️ Ad: Loading timed out, skipping to content.");
                handleSkip();
            }
        }, 8000);

        // Hard Safety: Auto-complete after 25 seconds regardless
        const safetyTimer = setTimeout(() => {
            handleSkip();
        }, 25000);

        return () => {
            clearTimeout(loadingFallback);
            clearTimeout(safetyTimer);
        };
    }, [spotId]);

    // Separate useEffect for the countdown to ensure it's reliable
    useEffect(() => {
        if (countdown > 0) {
            const timer = setTimeout(() => {
                setCountdown(prev => prev - 1);
            }, 1000);
            return () => clearTimeout(timer);
        } else {
            setCanSkip(true);
        }
    }, [countdown]);

    const handleSkip = () => {
        setAdPlaying(false);
        onAdComplete();
    };

    if (!adPlaying) return null;

    return (
        <div className={styles.videoAdOverlay}>
            {/* Ad Badge */}
            <div className={styles.adBadge}>
                <span>Advertisement</span>
            </div>

            {/* TrafficStars Video Container */}
            <div className={styles.adContainer} ref={adContainerRef}>
                {/* If on localhost, show a demo video since TrafficStars might not serve real ads to localhost */}
                {isLocalhost && (
                    <video
                        autoPlay
                        muted
                        playsInline
                        className="w-full h-full object-contain"
                        onEnded={handleSkip}
                    >
                        <source src="https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ForBiggerBlazes.mp4" type="video/mp4" />
                    </video>
                )}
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
