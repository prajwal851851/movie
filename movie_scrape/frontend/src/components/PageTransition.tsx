import React, { useEffect, useState, useRef } from 'react';
import { useLocation } from 'react-router-dom';

export const PageTransition: React.FC = () => {
    const location = useLocation();
    const [isLoading, setIsLoading] = useState(true);
    const [progress, setProgress] = useState(0);
    const previousLocation = useRef(location.pathname);
    const progressInterval = useRef<number | null>(null);
    const hideTimeout = useRef<number | null>(null);
    const isInitialLoad = useRef(true);

    useEffect(() => {
        if (isInitialLoad.current) {
            setIsLoading(true);
            setProgress(10);

            progressInterval.current = setInterval(() => {
                setProgress((prev) => {
                    if (prev >= 95) return 95;
                    else if (prev >= 80) return prev + 1;
                    else if (prev >= 60) return prev + 5;
                    else if (prev >= 30) return prev + 10;
                    else return prev + 15;
                });
            }, 60);

            isInitialLoad.current = false;
            return;
        }

        if (previousLocation.current !== location.pathname) {
            setIsLoading(true);
            setProgress(15);

            if (progressInterval.current) clearInterval(progressInterval.current);
            if (hideTimeout.current) clearTimeout(hideTimeout.current);

            progressInterval.current = setInterval(() => {
                setProgress((prev) => {
                    if (prev >= 95) return 95;
                    else if (prev >= 80) return prev + 1;
                    else if (prev >= 60) return prev + 5;
                    else if (prev >= 30) return prev + 10;
                    else return prev + 15;
                });
            }, 60);

            previousLocation.current = location.pathname;
        }

        return () => {
            if (progressInterval.current) {
                clearInterval(progressInterval.current);
            }
        };
    }, [location.pathname]);

    useEffect(() => {
        if (isLoading) {
            let checkCount = 0;
            const maxChecks = 50;

            const checkContentLoaded = () => {
                checkCount++;

                const movieCards = document.querySelectorAll('.movie-card');
                const heroSlider = document.querySelector('.hero-slider');
                const carousels = document.querySelectorAll('[class*="carousel"]');
                const genericContent = document.querySelector('main, .page-container, .container, h1, #root > div > div');

                const hasSpecificContent = movieCards.length > 0 || heroSlider || carousels.length > 0;
                const hasGenericContent = genericContent && (genericContent.children?.length > 1 || genericContent.textContent?.length > 100);

                if (hasSpecificContent || hasGenericContent) {
                    setProgress(100);
                    hideTimeout.current = setTimeout(() => {
                        setIsLoading(false);
                        setProgress(0);
                        if (progressInterval.current) clearInterval(progressInterval.current);
                    }, 50);
                } else if (checkCount < maxChecks) {
                    setTimeout(checkContentLoaded, 30);
                } else {
                    setProgress(100);
                    hideTimeout.current = setTimeout(() => {
                        setIsLoading(false);
                        setProgress(0);
                        if (progressInterval.current) clearInterval(progressInterval.current);
                    }, 50);
                }
            };

            const startCheckTimer = setTimeout(checkContentLoaded, 50);

            return () => {
                clearTimeout(startCheckTimer);
                if (hideTimeout.current) clearTimeout(hideTimeout.current);
            };
        }
    }, [location.key, isLoading]);

    if (!isLoading) return null;

    return (
        <>
            {/* Minimal Top Progress Bar Only - No annoying full-screen overlay! */}
            <div className="page-loading-bar">
                <div
                    className="page-loading-progress"
                    style={{ width: `${progress}%` }}
                />
            </div>

            <style dangerouslySetInnerHTML={{
                __html: `
                .page-loading-bar {
                    position: fixed;
                    top: 0;
                    left: 0;
                    right: 0;
                    height: 3px;
                    z-index: 99999;
                    background: rgba(255, 255, 255, 0.05);
                }

                .page-loading-progress {
                    height: 100%;
                    background: linear-gradient(90deg, #dc2626, #ef4444, #f87171, #ef4444, #dc2626);
                    background-size: 200% 100%;
                    animation: shimmer 1.5s ease-in-out infinite;
                    box-shadow: 0 0 10px rgba(220, 38, 38, 0.5);
                    transition: width 0.2s cubic-bezier(0.4, 0, 0.2, 1);
                }

                @keyframes shimmer {
                    0% {
                        background-position: -200% 0;
                    }
                    100% {
                        background-position: 200% 0;
                    }
                }
            `}} />
        </>
    );
};
