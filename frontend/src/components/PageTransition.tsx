import React, { useEffect, useState, useRef } from 'react';
import { useLocation } from 'react-router-dom';

export const PageTransition: React.FC = () => {
    const location = useLocation();
    const [isLoading, setIsLoading] = useState(false);
    const [progress, setProgress] = useState(0);
    const previousLocation = useRef(location.pathname);
    const progressInterval = useRef<number | null>(null);
    const hideTimeout = useRef<number | null>(null);

    useEffect(() => {
        // Check if location actually changed
        if (previousLocation.current !== location.pathname) {
            // IMMEDIATELY show loading overlay
            setIsLoading(true);
            setProgress(10); // Start at 10% immediately

            // Clear any existing timers
            if (progressInterval.current) clearInterval(progressInterval.current);
            if (hideTimeout.current) clearTimeout(hideTimeout.current);

            // Gradually increase progress
            progressInterval.current = setInterval(() => {
                setProgress((prev) => {
                    if (prev >= 95) {
                        return 95; // Stay at 95% until page actually loads
                    } else if (prev >= 80) {
                        return prev + 1; // Slow down near the end
                    } else if (prev >= 60) {
                        return prev + 3;
                    } else if (prev >= 30) {
                        return prev + 5;
                    } else {
                        return prev + 8; // Fast initial progress
                    }
                });
            }, 150);

            previousLocation.current = location.pathname;
        }

        // Cleanup and complete when location is fully loaded
        return () => {
            if (progressInterval.current) {
                clearInterval(progressInterval.current);
            }
        };
    }, [location.pathname]);

    // This effect runs AFTER the new page component mounts
    useEffect(() => {
        if (isLoading) {
            // Small delay to ensure DOM is ready
            const completeTimer = setTimeout(() => {
                // Jump to 100%
                setProgress(100);

                // Hide overlay after showing 100% briefly
                hideTimeout.current = setTimeout(() => {
                    setIsLoading(false);
                    setProgress(0);
                    if (progressInterval.current) {
                        clearInterval(progressInterval.current);
                    }
                }, 500); // Show 100% for 500ms before hiding
            }, 100);

            return () => {
                clearTimeout(completeTimer);
                if (hideTimeout.current) clearTimeout(hideTimeout.current);
            };
        }
    }, [location.key, isLoading]); // location.key changes when navigation completes

    if (!isLoading) return null;

    return (
        <>
            {/* Top Progress Bar */}
            <div className="page-loading-bar">
                <div
                    className="page-loading-progress"
                    style={{ width: `${progress}%` }}
                />
            </div>

            {/* Full Screen Loading Overlay */}
            <div className={`page-transition-overlay ${progress === 100 ? 'fade-out' : ''}`}>
                <div className="transition-content">
                    <div className="spinner-wrapper">
                        {/* Rotating spinner rings */}
                        <div className="spinner-ring"></div>
                        <div className="spinner-ring-2"></div>

                        {/* StreamFlix Logo in center */}
                        <div className="logo-center">
                            <span className="text-primary text-3xl md:text-5xl font-black">
                                StreamFlix
                            </span>
                        </div>
                    </div>

                    {/* Loading text with animated dots */}
                    <div className="loading-text">
                        <span>Loading</span>
                        <div className="loading-dots">
                            <span></span>
                            <span></span>
                            <span></span>
                        </div>
                    </div>

                    {/* Progress percentage */}
                    <div className="progress-percent">
                        {Math.round(progress)}%
                    </div>
                </div>
            </div>

            <style dangerouslySetInnerHTML={{
                __html: `
                .page-loading-bar {
                    position: fixed;
                    top: 0;
                    left: 0;
                    right: 0;
                    height: 4px;
                    z-index: 99999;
                    background: rgba(255, 255, 255, 0.05);
                }

                .page-loading-progress {
                    height: 100%;
                    background: linear-gradient(90deg, #dc2626, #ef4444, #f87171, #ef4444, #dc2626);
                    background-size: 200% 100%;
                    animation: shimmer 1.5s ease-in-out infinite;
                    box-shadow: 0 0 20px rgba(220, 38, 38, 0.6), 0 0 40px rgba(220, 38, 38, 0.3);
                    transition: width 0.4s cubic-bezier(0.4, 0, 0.2, 1);
                }

                .page-transition-overlay {
                    position: fixed;
                    top: 0;
                    left: 0;
                    right: 0;
                    bottom: 0;
                    z-index: 99998;
                    background: linear-gradient(135deg, rgba(10, 10, 10, 0.98) 0%, rgba(15, 15, 15, 0.98) 100%);
                    backdrop-filter: blur(12px);
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    animation: fadeIn 0.15s ease-out;
                    opacity: 1;
                    transition: opacity 0.4s ease-out;
                }

                .page-transition-overlay.fade-out {
                    opacity: 0;
                }

                .transition-content {
                    display: flex;
                    flex-direction: column;
                    align-items: center;
                    gap: 2rem;
                }

                .spinner-wrapper {
                    position: relative;
                    width: 160px;
                    height: 160px;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                }

                .spinner-ring {
                    position: absolute;
                    width: 140px;
                    height: 140px;
                    border: 4px solid transparent;
                    border-top-color: #dc2626;
                    border-right-color: #dc2626;
                    border-radius: 50%;
                    animation: spin 1.2s cubic-bezier(0.5, 0, 0.5, 1) infinite;
                    filter: drop-shadow(0 0 10px rgba(220, 38, 38, 0.5));
                }

                .spinner-ring-2 {
                    position: absolute;
                    width: 110px;
                    height: 110px;
                    border: 3px solid transparent;
                    border-bottom-color: #ef4444;
                    border-left-color: #ef4444;
                    border-radius: 50%;
                    animation: spin 1.5s cubic-bezier(0.5, 0, 0.5, 1) infinite reverse;
                    filter: drop-shadow(0 0 8px rgba(239, 68, 68, 0.4));
                }

                .logo-center {
                    position: relative;
                    z-index: 2;
                    animation: pulse 2s ease-in-out infinite;
                    text-align: center;
                }

                .loading-text {
                    display: flex;
                    align-items: center;
                    gap: 0.5rem;
                    color: rgba(255, 255, 255, 0.8);
                    font-size: 1.125rem;
                    font-weight: 600;
                    letter-spacing: 0.05em;
                }

                .loading-dots {
                    display: flex;
                    gap: 0.4rem;
                    align-items: center;
                }

                .loading-dots span {
                    width: 7px;
                    height: 7px;
                    background: #dc2626;
                    border-radius: 50%;
                    animation: bounce 1.4s infinite ease-in-out both;
                    box-shadow: 0 0 8px rgba(220, 38, 38, 0.6);
                }

                .loading-dots span:nth-child(1) {
                    animation-delay: -0.32s;
                }

                .loading-dots span:nth-child(2) {
                    animation-delay: -0.16s;
                }

                .progress-percent {
                    color: rgba(255, 255, 255, 0.5);
                    font-size: 0.875rem;
                    font-weight: 700;
                    font-variant-numeric: tabular-nums;
                    letter-spacing: 0.1em;
                }

                @keyframes fadeIn {
                    from {
                        opacity: 0;
                    }
                    to {
                        opacity: 1;
                    }
                }

                @keyframes shimmer {
                    0% {
                        background-position: -200% 0;
                    }
                    100% {
                        background-position: 200% 0;
                    }
                }

                @keyframes spin {
                    0% {
                        transform: rotate(0deg);
                    }
                    100% {
                        transform: rotate(360deg);
                    }
                }

                @keyframes pulse {
                    0%, 100% {
                        transform: scale(1);
                        opacity: 1;
                    }
                    50% {
                        transform: scale(1.05);
                        opacity: 0.95;
                    }
                }

                @keyframes bounce {
                    0%, 80%, 100% {
                        transform: scale(0);
                        opacity: 0.5;
                    }
                    40% {
                        transform: scale(1.2);
                        opacity: 1;
                    }
                }
            `}} />
        </>
    );
};
