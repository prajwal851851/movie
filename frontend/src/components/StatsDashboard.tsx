import React, { useState, useEffect } from 'react';
import { apiService } from '../services/api.service';
import type { Stats } from '../types';

export const StatsDashboard: React.FC = () => {
    const [stats, setStats] = useState<Stats | null>(null);
    const [loading, setLoading] = useState(true);
    const [genreType, setGenreType] = useState<'overall' | 'movie' | 'series'>('overall');

    useEffect(() => {
        const fetchStats = async () => {
            try {
                const data = await apiService.getStats();
                setStats(data);
            } catch (error) {
                console.error('Error fetching stats:', error);
            } finally {
                setLoading(false);
            }
        };
        fetchStats();
    }, []);

    if (loading) return (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-12 animate-pulse">
            {[1, 2, 3, 4].map(i => (
                <div key={i} className="bg-dark-800/50 h-32 rounded-2xl border border-white/5" />
            ))}
        </div>
    );

    if (!stats) return null;

    const currentGenres = stats.genres[genreType];

    return (
        <div className="space-y-8 mb-12">
            {/* Primary Stats Grid */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                <div className="bg-gradient-to-br from-primary/20 to-transparent p-6 rounded-2xl border border-primary/20 backdrop-blur-sm">
                    <p className="text-dark-400 text-sm font-bold uppercase tracking-wider mb-1">Total Content</p>
                    <h3 className="text-3xl font-black text-white">{stats.total_items.toLocaleString()}</h3>
                    <div className="flex gap-4 mt-2 text-xs font-semibold">
                        <span className="text-primary">{stats.total_movies} Movies</span>
                        <span className="text-blue-400">{stats.total_series} Series</span>
                    </div>
                </div>

                <div className="bg-dark-800/40 p-6 rounded-2xl border border-white/5 backdrop-blur-sm">
                    <p className="text-dark-400 text-sm font-bold uppercase tracking-wider mb-1">Library Health</p>
                    <h3 className="text-3xl font-black text-white">{stats.total_streaming_links.toLocaleString()}</h3>
                    <p className={`text-xs font-semibold mt-2 ${stats.broken_links > 0 ? 'text-red-400' : 'text-green-500'}`}>
                        {stats.broken_links} issues / Across {stats.items_with_links} titles
                    </p>
                </div>

                <div className="bg-dark-800/40 p-6 rounded-2xl border border-white/5 backdrop-blur-sm">
                    <p className="text-dark-400 text-sm font-bold uppercase tracking-wider mb-1">Growth (7d)</p>
                    <h3 className="text-3xl font-black text-white">+{stats.growth.last_7d}</h3>
                    <p className="text-dark-500 text-xs font-semibold mt-2 uppercase">
                        {stats.growth.last_24h} in last 24 hours
                    </p>
                </div>

                <div className="bg-dark-800/40 p-6 rounded-2xl border border-white/5 backdrop-blur-sm">
                    <p className="text-dark-400 text-sm font-bold uppercase tracking-wider mb-1">Engagement</p>
                    <h3 className="text-3xl font-black text-white">{stats.engagement.total_reviews}</h3>
                    <div className="flex gap-3 mt-2 text-[10px] font-bold uppercase">
                        <span className="text-green-400">{stats.engagement.total_likes} Likes</span>
                        <span className="text-red-400">{stats.engagement.total_dislikes} Dislikes</span>
                    </div>
                </div>
            </div>

            {/* Middle Section: Genres & Sources */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
                {/* Genre Distribution */}
                <div className="bg-dark-800/20 p-6 rounded-3xl border border-white/5 relative group">
                    <div className="flex items-center justify-between mb-6">
                        <h4 className="text-sm font-bold text-white uppercase tracking-widest flex items-center gap-2">
                            <span className="w-2 h-2 bg-primary rounded-full" />
                            Genre Distribution
                        </h4>
                        <div className="flex bg-dark-900/50 p-1 rounded-lg border border-white/5">
                            {(['overall', 'movie', 'series'] as const).map(t => (
                                <button
                                    key={t}
                                    onClick={() => setGenreType(t)}
                                    className={`px-3 py-1 rounded-md text-[10px] font-bold uppercase transition-all ${genreType === t ? 'bg-primary text-white shadow-lg' : 'text-dark-400 hover:text-white'
                                        }`}
                                >
                                    {t}
                                </button>
                            ))}
                        </div>
                    </div>
                    <div className="flex flex-wrap gap-2">
                        {Object.entries(currentGenres).map(([genre, count]) => (
                            <div
                                key={genre}
                                className="bg-white/5 hover:bg-white/10 border border-white/10 px-4 py-2 rounded-xl transition-all group/item hover:border-primary/30"
                            >
                                <span className="text-gray-300 text-xs font-semibold">{genre}</span>
                                <span className="ml-2 text-primary font-bold text-xs">{count}</span>
                            </div>
                        ))}
                    </div>
                </div>

                {/* Source Sites */}
                <div className="bg-dark-800/20 p-6 rounded-3xl border border-white/5">
                    <h4 className="text-sm font-bold text-white uppercase tracking-widest mb-6 flex items-center gap-2">
                        <span className="w-2 h-2 bg-blue-500 rounded-full" />
                        Source Sites
                    </h4>
                    <div className="space-y-3">
                        {Object.entries(stats.site_distribution).sort((a, b) => b[1].total - a[1].total).slice(0, 5).map(([site, data]) => (
                            <div key={site} className="flex items-center gap-4 bg-white/5 p-3 rounded-2xl border border-white/5">
                                <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-blue-500/20 to-primary/20 flex items-center justify-center font-black text-blue-400">
                                    {site.charAt(0).toUpperCase()}
                                </div>
                                <div className="flex-1">
                                    <div className="flex justify-between items-end mb-1">
                                        <span className="text-xs font-bold text-white">{site}</span>
                                        <span className="text-[10px] text-dark-400 font-bold">{data.total.toLocaleString()} total</span>
                                    </div>
                                    <div className="w-full h-1.5 bg-dark-900 rounded-full overflow-hidden flex">
                                        <div
                                            className="h-full bg-primary"
                                            style={{ width: `${(data.movie / data.total) * 100}%` }}
                                        />
                                        <div
                                            className="h-full bg-blue-500"
                                            style={{ width: `${(data.series / data.total) * 100}%` }}
                                        />
                                    </div>
                                    <div className="flex gap-4 mt-1 text-[8px] font-bold uppercase tracking-tight">
                                        <span className="text-primary">{data.movie} Movies</span>
                                        <span className="text-blue-500">{data.series} Series</span>
                                    </div>
                                </div>
                            </div>
                        ))}
                    </div>
                </div>
            </div>
        </div>
    );
};
