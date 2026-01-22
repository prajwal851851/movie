import React, { useEffect, useRef } from 'react';

/**
 * SocialBar Component
 * Notification-style high-engagement ad format
 */
export const SocialBar: React.FC = () => {
    const bannerRef = useRef<HTMLDivElement>(null);
    const isLocal = window.location.hostname === 'localhost';

    // Using current active spot as fallback
    const spotId = "76dd0e57bb1142a28b4018d6f819315a";

    useEffect(() => {
        if (isLocal) return;

        const script = document.createElement('script');
        script.type = 'text/javascript';
        script.src = `https://cdn.tsyndicate.com/sdk/v1/n.js`;
        script.setAttribute('data-ts-spot', spotId);
        script.setAttribute('data-ts-type', 'social-bar'); // Specific format trigger
        script.async = true;
        script.defer = true;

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
