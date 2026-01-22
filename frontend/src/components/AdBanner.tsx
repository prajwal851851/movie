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

    // Detect if we are on a mobile device more reliably
    const isMobileDevice = () => {
        return /iPhone|iPad|iPod|Android/i.test(navigator.userAgent) || window.innerWidth < 768;
    };

    const isDesktop = !isMobileDevice();
    const activeSpot = (isDesktop && desktopSpot) ? desktopSpot : spot;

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
        const iframeSrc = `https://tsyndicate.com/iframes2/${activeSpot}.html?w=${width}&h=${height}`;

        return (
            <div className={`flex justify-center items-center overflow-hidden rounded-xl bg-dark-800/20 border border-white/5 mx-auto ${className}`}
                style={{ width: width.includes('px') ? width : `${width}px`, height: height.includes('px') ? height : `${height}px` }}>
                <iframe
                    src={iframeSrc}
                    width={width}
                    height={height}
                    frameBorder="0"
                    scrolling="no"
                    style={{ border: 'none' }}
                    sandbox="allow-same-origin allow-popups allow-forms allow-scripts"
                />
            </div>
        );
    }

    // Default render for sliders/popups
    return (
        <div
            className={`flex justify-center items-center overflow-hidden rounded-xl bg-dark-800/20 border border-white/5 mx-auto ${className}`}
            style={{ minWidth: width.includes('px') ? width : `${width}px`, minHeight: height.includes('px') ? height : `${height}px` }}
        >
            <div ref={bannerRef} className="w-full h-full flex justify-center items-center" />
        </div>
    );
};
