import { useEffect } from 'react';

/**
 * Safe Ad Blocker - Client-side only
 * This removes ads AFTER the player loads, so it won't break video authentication
 */
export const useAdBlocker = (iframeRef: React.RefObject<HTMLIFrameElement | null>) => {
    useEffect(() => {
        if (!iframeRef.current) return;

        const iframe = iframeRef.current;

        // Wait for iframe to load completely (CRITICAL!)
        const handleLoad = () => {
            // Wait 3 seconds for video player to authenticate
            // This is the key: let the video tokens load first
            setTimeout(() => {
                try {
                    // Try to access iframe content (may be blocked by CORS in production)
                    const iframeDoc = iframe.contentDocument || iframe.contentWindow?.document;

                    if (iframeDoc) {
                        // Inject CSS to hide common ad elements
                        const style = iframeDoc.createElement('style');
                        style.textContent = `
                            /* Hide ad containers */
                            [id*="ad-"], [class*="ad-"], [id*="ads"], [class*="ads"],
                            [id*="sponsor"], [class*="sponsor"],
                            [id*="popup"], [class*="popup"],
                            [id*="overlay"], [class*="overlay"]:not([class*="player"]):not([class*="video"]) {
                                display: none !important;
                                visibility: hidden !important;
                                opacity: 0 !important;
                                pointer-events: none !important;
                            }
                            
                            /* Hide iframes that are likely ads */
                            iframe:not([src*="vidsrc"]):not([src*="player"]):not([src*="embed"]) {
                                display: none !important;
                            }
                            
                            /* Prevent scrolljacking */
                           body {
                                overflow: hidden !important;
                            }
                        `;
                        iframeDoc.head.appendChild(style);

                        // Remove ad scripts (after a delay)
                        setTimeout(() => {
                            const scripts = iframeDoc.querySelectorAll('script[src*="ad"], script[src*="banner"], script[src*="popup"]');
                            scripts.forEach(script => script.remove());
                        }, 1000);
                    }
                } catch (e) {
                    // CORS blocked - this is normal for cross-origin iframes
                    // In production, we can't access iframe content, which is GOOD
                    // because it means we're not breaking the authentication
                    console.log('Ad blocker: CORS blocked (expected in production)');
                }
            }, 3000); // 3 second delay is critical!
        };

        iframe.addEventListener('load', handleLoad);

        return () => {
            iframe.removeEventListener('load', handleLoad);
        };
    }, [iframeRef]);
};
