import React, { useEffect, useRef } from 'react';
import { ADS_TEMPORARILY_DISABLED } from '../config/ads';

interface AdBannerProps {
    spot: string; // Mobile spot (default)
    desktopSpot?: string; // Optional desktop spot
    width?: string;
    height?: string;
    type?: 'banner' | 'slider';
    className?: string;
    noStyle?: boolean; // New prop to skip default styling
}

export const AdBanner: React.FC<AdBannerProps> = ({ spot: _spot, desktopSpot: _desktopSpot, width = '300', height = '250', type = 'banner', className = '', noStyle = false }) => {
    // TEMP: ads disabled — remove this block when re-enabling (see src/config/ads.ts)
    if (ADS_TEMPORARILY_DISABLED) return null;

    const bannerRef = useRef<HTMLDivElement>(null);

    // Use the spot ID that we know is currently active and working
    const activeSpot = "76dd0e57bb1142a28b4018d6f819315a";

    // Video Slider still uses JS injection as it's a floating element
    useEffect(() => {
        // Skip for banner as it uses iframe return
        if (!bannerRef.current || type === 'banner') return;

        bannerRef.current.innerHTML = '';
        const script = document.createElement('script');
        script.type = 'text/javascript';
        script.src = `https://cdn.tsyndicate.com/sdk/v1/mi.js`;
        script.setAttribute('data-ts-spot', activeSpot);
        script.setAttribute('data-ts-width', width.includes('px') ? width : `${width}px`);
        script.setAttribute('data-ts-height', height.includes('px') ? height : `${height}px`);
        script.async = true;
        script.defer = true;
        bannerRef.current.appendChild(script);

        return () => { if (bannerRef.current) bannerRef.current.innerHTML = ''; };
    }, [activeSpot, width, height, type]);

    // Conditional render for Banner (Iframe)
    if (type === 'banner') {
        const iframeSrc = `https://runative-syndicate.com/iframes2/${activeSpot}.html`;

        const containerStyles = noStyle
            ? `flex justify-center items-center mx-auto ${className}`
            : `flex justify-center items-center overflow-hidden rounded-xl bg-dark-800/20 border border-white/5 mx-auto ${className}`;

        return (
            <div className={containerStyles}
                style={{ width: width.includes('px') ? width : `${width}px`, height: height.includes('px') ? height : `${height}px` }}>
                <iframe
                    src={iframeSrc}
                    width={width}
                    height={height}
                    frameBorder="0"
                    scrolling="no"
                    style={{ border: 'none', background: 'transparent' }}
                    title="Advertisement"
                />
            </div>
        );
    }

    // Default render for sliders/popups
    const containerStyles = noStyle
        ? `flex justify-center items-center mx-auto ${className}`
        : `flex justify-center items-center overflow-hidden rounded-xl bg-dark-800/20 border border-white/5 mx-auto ${className}`;

    return (
        <div
            className={containerStyles}
            style={{ minWidth: width.includes('px') ? width : `${width}px`, minHeight: height.includes('px') ? height : `${height}px` }}
        >
            <div ref={bannerRef} className="w-full h-full flex justify-center items-center" />
        </div>
    );
};
