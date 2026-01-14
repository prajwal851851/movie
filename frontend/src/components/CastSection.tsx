import React from 'react';
import { Link } from 'react-router-dom';

interface CastMember {
    id: number;
    name: string;
    character: string;
    profile_path: string | null;
}

interface CastSectionProps {
    cast: CastMember[];
    loading: boolean;
}

export const CastSection: React.FC<CastSectionProps> = ({ cast, loading }) => {
    if (loading) {
        return (
            <div className="space-y-6 animate-pulse pt-12 border-t border-white/5">
                <div className="h-8 bg-white/5 rounded w-48 mx-auto md:mx-0"></div>
                <div className="flex gap-4 overflow-hidden justify-center md:justify-start">
                    {[1, 2, 3, 4, 5, 6].map((i) => (
                        <div key={i} className="min-w-[140px] space-y-3">
                            <div className="aspect-[2/3] bg-white/5 rounded-2xl"></div>
                            <div className="h-4 bg-white/5 rounded w-3/4 mx-auto md:mx-0"></div>
                            <div className="h-3 bg-white/5 rounded w-1/2 mx-auto md:mx-0"></div>
                        </div>
                    ))}
                </div>
            </div>
        );
    }

    if (!cast || cast.length === 0) return null;

    return (
        <section className="space-y-6 pt-12 border-t border-white/5">
            <div className="flex flex-col md:flex-row md:items-end justify-between gap-2 border-b border-white/5 pb-4">
                <div className="space-y-1 text-center md:text-left">
                    <h2 className="text-xl md:text-2xl font-black tracking-tight text-white uppercase italic">
                        Top Billed Cast
                    </h2>
                    <p className="text-[11px] md:text-xs text-gray-400 font-bold uppercase tracking-widest flex items-center justify-center md:justify-start gap-2">
                        <span className="w-1.5 h-1.5 bg-primary rounded-full animate-pulse"></span>
                        Click on an actor/actress to explore their full film history
                    </p>
                </div>
            </div>

            <div className="relative group">
                <div className="flex gap-4 overflow-x-auto pb-6 scrollbar-hide snap-x px-4 md:px-0">
                    {cast.map((member) => (
                        <Link
                            key={member.id}
                            to={`/person/${member.id}`}
                            className="min-w-[140px] max-w-[140px] group/item snap-start block"
                        >
                            <div className="relative aspect-[2/3] overflow-hidden rounded-2xl bg-white/5 border border-white/10 transition-all group-hover/item:border-primary/50 group-hover/item:shadow-[0_0_20px_rgba(229,9,20,0.15)]">
                                {member.profile_path ? (
                                    <img
                                        src={`https://image.tmdb.org/t/p/w200${member.profile_path}`}
                                        alt={member.name}
                                        className="w-full h-full object-cover transition-transform duration-500 group-hover/item:scale-110"
                                        loading="lazy"
                                    />
                                ) : (
                                    <div className="w-full h-full flex items-center justify-center bg-gray-900">
                                        <svg className="w-12 h-12 text-gray-700" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1} d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
                                        </svg>
                                    </div>
                                )}
                                <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-transparent to-transparent opacity-0 group-hover/item:opacity-100 transition-opacity"></div>
                            </div>

                            <div className="mt-3 space-y-0.5 text-center md:text-left">
                                <h3 className="text-sm font-bold text-white truncate group-hover/item:text-primary transition-colors">
                                    {member.name}
                                </h3>
                                <p className="text-[11px] text-gray-500 font-medium truncate italic leading-tight">
                                    {member.character}
                                </p>
                            </div>
                        </Link>
                    ))}
                </div>

                {/* Gradient shadows for hint of more content (Desktop only) */}
                <div className="hidden md:block absolute right-0 top-0 bottom-6 w-24 bg-gradient-to-l from-black via-black/40 to-transparent pointer-events-none z-10"></div>
            </div>
        </section>
    );
};
