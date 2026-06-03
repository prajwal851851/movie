import React from 'react';
import { SEOMeta } from '../components/SEOMeta';
import { FeedbackForm } from '../components/FeedbackForm';

export const Feedback: React.FC = () => {
    return (
        <div className="min-h-screen bg-dark-900">
            <SEOMeta
                title="Leave a note — StreamMux"
                description="Tell us what's working or what's broken on StreamMux."
            />

            <div className="max-w-xl mx-auto px-6 py-16 md:py-20">
                <h1 className="text-3xl font-bold text-white mb-2">Leave a note</h1>
                <p className="text-dark-300 text-sm mb-8">
                    I read these myself. Doesn&apos;t have to be long or polite — just honest.
                </p>

                <div className="bg-dark-800/50 border border-white/10 rounded-xl p-6">
                    <FeedbackForm pageUrl={window.location.href} />
                </div>

                <p className="mt-6 text-center text-dark-500 text-xs">
                    Need something formal?{' '}
                    <a href="/contact" className="text-dark-300 underline hover:text-white">
                        Contact page
                    </a>
                </p>
            </div>
        </div>
    );
};
