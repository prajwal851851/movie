import React, { useState } from 'react';
import { AdBanner } from './AdBanner';
import { X } from 'lucide-react';
import { ADS_TEMPORARILY_DISABLED } from '../config/ads';

export const StickyFooterAd: React.FC = () => {
    // TEMP: ads disabled — remove when re-enabling (see src/config/ads.ts)
    if (ADS_TEMPORARILY_DISABLED) return null;

    const [isVisible, setIsVisible] = useState(true);

    if (!isVisible) return null;

    return (
        <div className="fixed bottom-0 left-0 right-0 z-[9999] flex flex-col items-center pointer-events-none group/footer animate-slide-up">
            <div className="relative pointer-events-auto">
                <button
                    onClick={() => setIsVisible(false)}
                    className="absolute -top-7 right-2 bg-black/60 hover:bg-black text-white p-1 rounded-t-lg backdrop-blur-md border border-white/10 border-b-0 transition-all z-20 hover:scale-110 active:scale-95"
                    title="Close advertisement"
                >
                    <X size={14} />
                </button>
                <div className="bg-black/95 p-[1px] rounded-t-xl border border-white/10 border-b-0 shadow-[0_-15px_50px_rgba(0,0,0,0.9)] overflow-hidden transition-all duration-300 transform group-hover/footer:translate-y-[-2px]">
                    <div className="absolute top-1 left-2 bg-black/40 text-[7px] uppercase tracking-tighter px-1 rounded text-white/30 pointer-events-none z-10">
                        Sponsored
                    </div>
                    {/* Using the working banner hash with noStyle for perfect fit */}
                    <div className="flex items-center justify-center">
                        <AdBanner
                            spot="76dd0e57bb1142a28b4018d6f819315a"
                            width="728"
                            height="90"
                            noStyle={true}
                            className="hidden md:flex"
                        />
                        <AdBanner
                            spot="76dd0e57bb1142a28b4018d6f819315a"
                            width="320"
                            height="50"
                            noStyle={true}
                            className="flex md:hidden"
                        />
                    </div>
                </div>
            </div>
        </div>
    );
};
