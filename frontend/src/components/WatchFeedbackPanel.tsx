import React, { useState, useEffect } from 'react';
import { createPortal } from 'react-dom';
import { FeedbackForm } from './FeedbackForm';
import { useAuth } from '../context/AuthContext';
import {
    wasWatchFeedbackShownToday,
    markWatchFeedbackShownToday,
} from '../utils/feedbackDaily';

export const WatchFeedbackPanel: React.FC = () => {
    const { user, loading: authLoading } = useAuth();
    const [visible, setVisible] = useState(false);
    const [mounted, setMounted] = useState(false);
    const [checked, setChecked] = useState(false);

    const userId = user?.id ?? null;

    useEffect(() => {
        setMounted(true);
    }, []);

    useEffect(() => {
        if (!mounted || authLoading) return;

        if (wasWatchFeedbackShownToday(userId)) {
            setVisible(false);
        } else {
            markWatchFeedbackShownToday(userId);
            setVisible(true);
        }
        setChecked(true);
    }, [mounted, authLoading, userId]);

    const dismiss = () => setVisible(false);

    useEffect(() => {
        if (!visible) return;

        window.scrollTo(0, 0);
        const scrollY = window.scrollY;

        const body = document.body;
        const html = document.documentElement;
        const prevBody = {
            position: body.style.position,
            top: body.style.top,
            left: body.style.left,
            right: body.style.right,
            width: body.style.width,
            overflow: body.style.overflow,
        };
        const prevHtmlOverflow = html.style.overflow;

        body.style.position = 'fixed';
        body.style.top = `-${scrollY}px`;
        body.style.left = '0';
        body.style.right = '0';
        body.style.width = '100%';
        body.style.overflow = 'hidden';
        html.style.overflow = 'hidden';

        const onKey = (e: KeyboardEvent) => {
            if (e.key === 'Escape') setVisible(false);
        };
        const blockScroll = (e: Event) => e.preventDefault();

        window.addEventListener('keydown', onKey);
        window.addEventListener('wheel', blockScroll, { passive: false });
        window.addEventListener('touchmove', blockScroll, { passive: false });

        return () => {
            body.style.position = prevBody.position;
            body.style.top = prevBody.top;
            body.style.left = prevBody.left;
            body.style.right = prevBody.right;
            body.style.width = prevBody.width;
            body.style.overflow = prevBody.overflow;
            html.style.overflow = prevHtmlOverflow;
            window.scrollTo(0, scrollY);
            window.removeEventListener('keydown', onKey);
            window.removeEventListener('wheel', blockScroll);
            window.removeEventListener('touchmove', blockScroll);
        };
    }, [visible]);

    if (!mounted || !checked || !visible) {
        return null;
    }

    return createPortal(
        <div
            className="fixed inset-0 z-[9999] flex items-start sm:items-center md:items-start justify-center p-3 sm:p-4 md:p-6 pt-[4.5rem] sm:pt-20 md:pt-24 bg-black/92 backdrop-blur-md overscroll-none overflow-hidden"
            onWheel={(e) => e.preventDefault()}
            onTouchMove={(e) => e.preventDefault()}
            role="dialog"
            aria-modal="true"
            aria-labelledby="watch-feedback-title"
        >
            <div className="relative w-full max-w-[340px] sm:max-w-md md:max-w-lg bg-dark-800 border border-white/10 rounded-xl sm:rounded-2xl shadow-2xl overflow-hidden">
                <button
                    type="button"
                    onClick={dismiss}
                    className="absolute top-2.5 right-2.5 sm:top-3 sm:right-3 z-10 w-9 h-9 sm:w-10 sm:h-10 flex items-center justify-center rounded-full text-dark-300 hover:text-white hover:bg-white/10 transition-colors text-lg"
                    aria-label="Close"
                >
                    ✕
                </button>

                <div className="p-4 sm:p-6 md:p-7">
                    <h2
                        id="watch-feedback-title"
                        className="text-lg sm:text-xl font-bold text-white pr-9 sm:pr-10 leading-snug"
                    >
                        Quick sec — how&apos;s StreamMux?
                    </h2>
                    <p className="text-dark-300 text-xs sm:text-sm mt-1.5 sm:mt-2 mb-4 sm:mb-5 md:mb-6 leading-relaxed">
                        General feedback about the site (not this movie). Optional — skip anytime.
                    </p>

                    <FeedbackForm
                        watchOverlay
                        pageUrl={window.location.href}
                        onSent={dismiss}
                        skipLabel="No thanks"
                        skipLabelDesktop="No thanks — continue to movie"
                        onSkip={dismiss}
                    />
                </div>
            </div>
        </div>,
        document.body,
    );
};
