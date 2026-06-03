import React, { useState } from 'react';
import { apiService } from '../services/api.service';
import type { Movie } from '../types';

type FeedbackCategory = 'general' | 'bug' | 'feature' | 'content' | 'other';

const QUICK_TAGS: { value: FeedbackCategory; label: string }[] = [
    { value: 'bug', label: 'Site acting weird' },
    { value: 'content', label: 'Player / links' },
    { value: 'feature', label: 'Wish you had…' },
    { value: 'general', label: 'Just a note' },
];

interface FeedbackFormProps {
    movie?: Movie | null;
    pageUrl?: string;
    onSent?: () => void;
    onSkip?: () => void;
    compact?: boolean;
    large?: boolean;
    watchOverlay?: boolean;
    skipLabel?: string;
    skipLabelDesktop?: string;
}

export const FeedbackForm: React.FC<FeedbackFormProps> = ({
    movie,
    pageUrl,
    onSent,
    onSkip,
    compact = false,
    large = false,
    watchOverlay = false,
    skipLabel,
    skipLabelDesktop,
}) => {
    const [message, setMessage] = useState('');
    const [category, setCategory] = useState<FeedbackCategory>('general');
    const [email, setEmail] = useState('');
    const [status, setStatus] = useState<'idle' | 'sending' | 'success' | 'error'>('idle');
    const [errorMessage, setErrorMessage] = useState('');

    const buildMessage = (body: string) => {
        const lines = [body.trim()];
        if (movie) {
            lines.unshift(`Re: "${movie.title}"${movie.year ? ` (${movie.year})` : ''} — ${movie.imdb_id}`);
        }
        return lines.join('\n\n');
    };

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        setStatus('sending');
        setErrorMessage('');

        const trimmed = message.trim();
        if (trimmed.length < 3) {
            setStatus('error');
            setErrorMessage('Write something — even a few words helps.');
            return;
        }

        if (email.trim()) {
            const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
            if (!emailRegex.test(email.trim())) {
                setStatus('error');
                setErrorMessage("That email doesn't look right. Fix it or leave it blank.");
                return;
            }
        }

        try {
            await apiService.submitFeedback({
                message: buildMessage(trimmed),
                category,
                email: email.trim() || undefined,
                page_url: pageUrl || window.location.href,
            });
            setMessage('');
            setEmail('');
            setStatus('success');
            setTimeout(() => {
                onSent?.();
            }, isWatch || large || compact ? 800 : 1500);
        } catch (err: unknown) {
            setErrorMessage(
                err instanceof Error ? err.message : "Couldn't send — try again in a bit."
            );
            setStatus('error');
        }
    };

    const pickTag = (label: string, value: FeedbackCategory) => {
        setCategory(value);
        if (!message.trim()) {
            setMessage(label === 'Just a note' ? '' : `${label}: `);
        }
    };

    const isWatch = watchOverlay;

    return (
        <form
            onSubmit={handleSubmit}
            className={
                isWatch
                    ? 'space-y-3 sm:space-y-4'
                    : large
                      ? 'space-y-5'
                      : compact
                        ? 'space-y-4'
                        : 'space-y-5'
            }
        >
            {!compact && (
                <p className="text-dark-300 text-sm leading-relaxed">
                    No formspeak — just say what you noticed. Name and email only if you want a reply.
                </p>
            )}

            <div>
                <label htmlFor="feedback-message" className="sr-only">
                    Your note
                </label>
                <textarea
                    id="feedback-message"
                    value={message}
                    onChange={(e) => setMessage(e.target.value)}
                    placeholder={
                        movie
                            ? `Anything off with "${movie.title}"? Or the site in general…`
                            : "What's bugging you? What's working? Doesn't have to be polished."
                    }
                    rows={isWatch ? 3 : large ? 5 : compact ? 4 : 5}
                    className={`w-full bg-dark-900/80 border border-white/10 rounded-lg text-white placeholder:text-dark-500 focus:outline-none focus:border-white/25 resize-none ${
                        isWatch
                            ? 'px-3 py-2.5 text-sm sm:px-3.5 sm:py-3 sm:text-base min-h-[72px] sm:min-h-[88px]'
                            : large
                              ? 'px-4 py-3.5 text-base min-h-[120px]'
                              : 'px-3 py-2.5 text-sm'
                    }`}
                />
            </div>

            <div>
                <p
                    className={`text-dark-400 mb-1.5 sm:mb-2 ${
                        isWatch || large ? 'text-xs sm:text-sm' : 'text-xs'
                    }`}
                >
                    Quick tap (optional)
                </p>
                <div className="flex flex-wrap gap-1.5 sm:gap-2">
                    {QUICK_TAGS.map((tag) => (
                        <button
                            key={tag.label}
                            type="button"
                            onClick={() => pickTag(tag.label, tag.value)}
                            className={`rounded-full border border-white/10 text-dark-200 hover:border-white/30 hover:text-white transition-colors ${
                                isWatch
                                    ? 'px-2.5 py-1 text-[11px] sm:px-3 sm:py-1.5 sm:text-xs'
                                    : large
                                      ? 'px-3.5 py-1.5 text-sm'
                                      : 'px-2.5 py-1 text-xs'
                            }`}
                        >
                            {tag.label}
                        </button>
                    ))}
                </div>
            </div>

            <div>
                <label
                    htmlFor="feedback-email"
                    className={`text-dark-400 block mb-1 sm:mb-1.5 ${
                        isWatch || large ? 'text-xs sm:text-sm' : 'text-xs'
                    }`}
                >
                    Email — only if you want a reply back
                </label>
                <input
                    id="feedback-email"
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="you@email.com"
                    className={`w-full bg-dark-900/80 border border-white/10 rounded-lg text-white placeholder:text-dark-500 focus:outline-none focus:border-white/25 ${
                        isWatch
                            ? 'px-3 py-2 text-sm sm:px-3.5 sm:py-2.5 sm:text-base'
                            : large
                              ? 'px-4 py-3 text-base'
                              : 'px-3 py-2 text-sm'
                    }`}
                />
            </div>

            {status === 'success' && (
                <p className="text-green-400/90 text-sm">Got it — thanks.</p>
            )}

            {status === 'error' && (
                <p className="text-red-400/90 text-sm">{errorMessage}</p>
            )}

            <div
                className={`flex gap-2 sm:gap-3 ${
                    isWatch ? 'flex-col-reverse md:flex-row' : 'flex-col-reverse sm:flex-row'
                }`}
            >
                {onSkip && (
                    <button
                        type="button"
                        onClick={onSkip}
                        className={`flex-1 text-dark-300 hover:text-white border border-white/10 rounded-lg transition-colors ${
                            isWatch
                                ? 'px-3 py-2.5 text-sm sm:px-4 sm:py-3'
                                : large
                                  ? 'px-5 py-3.5 text-base'
                                  : 'px-4 py-2.5 text-sm'
                        }`}
                    >
                        {isWatch && skipLabelDesktop ? (
                            <>
                                <span className="md:hidden">{skipLabel}</span>
                                <span className="hidden md:inline">{skipLabelDesktop}</span>
                            </>
                        ) : (
                            skipLabel ?? (compact ? 'Close' : 'Nah, skip for now')
                        )}
                    </button>
                )}
                <button
                    type="submit"
                    disabled={status === 'sending' || status === 'success'}
                    className={`flex-1 font-semibold bg-primary hover:bg-red-700 text-white rounded-lg disabled:opacity-50 transition-colors ${
                        isWatch
                            ? 'px-3 py-2.5 text-sm sm:px-4 sm:py-3'
                            : large
                              ? 'px-5 py-3.5 text-base'
                              : 'px-4 py-2.5 text-sm'
                    }`}
                >
                    {status === 'sending' ? 'Sending…' : status === 'success' ? 'Sent' : 'Send'}
                </button>
            </div>
        </form>
    );
};
