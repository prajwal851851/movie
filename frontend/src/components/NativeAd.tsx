import React, { useEffect } from 'react';

/**
 * NativeAd Component
 * Specifically configured as an Exit Popup as per User's TrafficStars setup.
 */
export const NativeAd: React.FC = () => {
    useEffect(() => {
        // Load the Exit Popup SDK using HTTPS explicitly
        const script = document.createElement('script');
        script.src = "https://cdn.runative-syndicate.com/sdk/v1/exit.popup.js";
        script.async = true;
        document.head.appendChild(script);

        script.onload = () => {
            if ((window as any).ExitPopupAd) {
                try {
                    (window as any).ExitPopupAd({
                        spot: "bf8a9c3f32534c739addae2f0d7d74ee",
                        type: "label-under",
                        cols: 4,
                        rows: 1,
                        title: "Suggested for you",
                        width: "80%",
                        cookieExpires: "3",
                        adsByPosition: "right",
                        extid: "{extid}",
                        styles: {
                            "image": { "padding-bottom": "150px" },
                            "label": { "text-align": "center", "font-family": "Inter, sans-serif" },
                            "thumb": { "width": "100%" },
                            "container": { "width": "100%", "height": "auto" },
                            "headlineLink": { "color": "#faf9f9", ":hover": { "color": "#3b82f6" }, "font-size": "14px", "font-weight": "bold" },
                            "brandnameLink": { "color": "#605858", ":hover": { "color": "#f4f4f4" }, "font-size": "10px", "font-weight": "normal" }
                        }
                    });
                } catch (e) {
                    // Silently fail in production
                }
            }
        };

        return () => {
            if (document.head.contains(script)) {
                document.head.removeChild(script);
            }
        };
    }, []);

    // This component is purely logic-based for the popup
    return null;
};
