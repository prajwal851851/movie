import React, { useState } from 'react';
import { AdBanner } from './AdBanner';
import { X } from 'lucide-react';

export const StickyFooterAd: React.FC = () => {
    const [isVisible, setIsVisible] = useState(true);

    if (!isVisible) return null;

    return (
        <div className="fixed bottom-0 left-0 right-0 z-[9999] flex flex-col items-center animate-slide-up">
            <div className="relative group">
                <button
                    onClick={() => setIsVisible(false)}
                    className="absolute -top-8 right-0 bg-dark-800/80 hover:bg-red-500/80 text-white p-1.5 rounded-t-lg backdrop-blur-sm border border-white/10 border-b-0 transition-all duration-300"
                    title="Close advertisement"
                >
                    <X size={16} />
                </button>
                <div className="bg-dark-900/95 backdrop-blur-md border-t border-white/10 shadow-2xl flex justify-center items-center overflow-hidden h-[60px] md:h-[100px]">
                    <div className="absolute top-1 left-4 bg-dark-800 text-[8px] uppercase tracking-widest px-1.5 py-0.5 rounded border border-white/10 text-white opacity-40 z-10">
                        Sponsored
                    </div>
                    {/* Using the working banner hash */}
                    <AdBanner spot="76dd0e57bb1142a28b4018d6f819315a" width="728" height="90" className="hidden md:flex" />
                    <AdBanner spot="76dd0e57bb1142a28b4018d6f819315a" width="300" height="50" className="flex md:hidden" />
                </div>
            </div>
        </div>
    );
};
