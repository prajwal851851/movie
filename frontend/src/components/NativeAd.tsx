import React, { useEffect } from 'react';

/**
 * NativeAd Component
 * Stable permanent grid format (Social/Native)
 */
export const NativeAd: React.FC = () => {
    const isLocal = window.location.hostname === 'localhost';

    useEffect(() => {
        // Load the Standard Native SDK
        const script = document.createElement('script');
        script.src = "https://cdn.runative-syndicate.com/sdk/v1/n.js";
        script.async = true;
        document.head.appendChild(script);

        return () => {
            if (document.head.contains(script)) {
                document.head.removeChild(script);
            }
        };
    }, []);

    return (
        <div className="w-full py-12 border-t border-white/5 bg-dark-900/50">
            <div className="max-w-7xl mx-auto px-4">
                <div className="text-[10px] text-gray-400 uppercase tracking-widest mb-6 font-bold text-center">
                    Suggested for you
                </div>

                {/* Real Ad Widget (Will show on production domain) */}
                {!isLocal ? (
                    <div
                        className="ts-native-widget"
                        data-ts-spot="bf8a9c3f32534c739addae2f0d7d74ee"
                        data-ts-type="label-under"
                        data-ts-cols="4"
                        data-ts-rows="1"
                        data-ts-width="100%"
                    ></div>
                ) : (
                    /* Local Placeholder (So you can see it on localhost) */
                    <div className="grid grid-cols-2 md:grid-cols-4 gap-4 opacity-30">
                        {[1, 2, 3, 4].map(i => (
                            <div key={i} className="space-y-2">
                                <div className="aspect-[16/9] bg-white/5 rounded-xl border border-white/10 flex items-center justify-center text-[10px] text-white/20">
                                    Native Ad Placeholder
                                </div>
                                <div className="h-3 bg-white/10 rounded w-full"></div>
                                <div className="h-2 bg-white/5 rounded w-2/3"></div>
                            </div>
                        ))}
                    </div>
                )}
            </div>
        </div>
    );
};
