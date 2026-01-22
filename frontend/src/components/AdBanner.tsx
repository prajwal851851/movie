import React, { useEffect, useRef } from 'react';

interface AdBannerProps {
    spot: string; // Mobile spot (default)
    desktopSpot?: string; // Optional desktop spot
    width?: string;
    height?: string;
    type?: 'banner' | 'slider';
    className?: string;
}

export const AdBanner: React.FC<AdBannerProps> = ({ spot, desktopSpot, width = '300', height = '250', type = 'banner', className = '' }) => {
    const bannerRef = useRef<HTMLDivElement>(null);

    useEffect(() => {
        if (!bannerRef.current) return;

        // Clear previous ad if any
        bannerRef.current.innerHTML = '';

        // Determine which spot to use based on screen width
        const isDesktop = window.innerWidth >= 768;
        const activeSpot = (isDesktop && desktopSpot) ? desktopSpot : spot;

        const script = document.createElement('script');
        script.type = 'text/javascript';

        if (type === 'banner') {
            script.src = `https://cdn.tsyndicate.com/sdk/v1/bi.js`;
            script.setAttribute('data-ts-spot', activeSpot);
            script.setAttribute('data-ts-width', width);
            script.setAttribute('data-ts-height', height);
        } else {
            // Video Slider / Instant Message type
            script.src = `https://cdn.tsyndicate.com/sdk/v1/mi.js`;
            script.setAttribute('data-ts-spot', activeSpot);
            script.setAttribute('data-ts-width', width.includes('px') ? width : `${width}px`);
            script.setAttribute('data-ts-height', height.includes('px') ? height : `${height}px`);
            script.setAttribute('data-ts-right', '10px');
            script.setAttribute('data-ts-bottom', '10px');
            script.setAttribute('data-ts-button-color', 'red');
            script.setAttribute('data-ts-instant-message', 'true');
            script.setAttribute('data-ts-cookie-expires', '1');
        }

        script.async = true;
        script.defer = true;

        bannerRef.current.appendChild(script);

        return () => {
            if (bannerRef.current) {
                bannerRef.current.innerHTML = '';
            }
        };
    }, [spot, desktopSpot, width, height, type]);

    return (
        <div
            className={`flex justify-center items-center overflow-hidden rounded-xl bg-dark-800/20 border border-white/5 mx-auto ${className}`}
            style={{ minWidth: width.includes('px') ? width : `${width}px`, minHeight: height.includes('px') ? height : `${height}px` }}
        >
            <div ref={bannerRef} className="w-full h-full flex justify-center items-center" />
        </div>
    );
};
