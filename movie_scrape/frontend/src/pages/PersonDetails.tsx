import React, { useState, useEffect } from 'react';
import { useParams, Link } from 'react-router-dom';
import { apiService } from '../services/api.service';
import { LoadingSpinner } from '../components/LoadingSpinner';

interface Person {
    name: string;
    biography: string;
    profile_path: string | null;
    place_of_birth?: string;
    birthday?: string;
    known_for_department?: string;
}

interface Credit {
    id: number;
    title: string;
    poster_path: string | null;
    media_type: string;
    release_date: string;
    character: string;
    vote_average: number;
}

export const PersonDetails: React.FC = () => {
    const { id } = useParams<{ id: string }>();
    const [person, setPerson] = useState<Person | null>(null);
    const [credits, setCredits] = useState<Credit[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);

    useEffect(() => {
        const fetchData = async () => {
            if (!id) return;
            setLoading(true);
            try {
                const [personData, creditsData] = await Promise.all([
                    apiService.getPersonDetails(Number(id)),
                    apiService.getPersonCredits(Number(id))
                ]);
                setPerson(personData);
                setCredits(creditsData.credits || []);
            } catch (err) {
                console.error("Error fetching person data:", err);
                setError("Failed to load person details.");
            } finally {
                setLoading(false);
            }
        };

        fetchData();
        window.scrollTo(0, 0);
    }, [id]);

    if (loading) return <div className="min-h-screen bg-black flex items-center justify-center"><LoadingSpinner size="lg" /></div>;
    if (error || !person) return <div className="min-h-screen bg-black flex items-center justify-center text-white">{error || "Person not found"}</div>;

    return (
        <div className="min-h-screen bg-black text-white pt-24 pb-12 px-4 md:px-8">
            <div className="max-w-7xl mx-auto space-y-12">

                {/* Person Header */}
                <div className="flex flex-col md:flex-row gap-8 items-start">
                    <div className="w-full md:w-64 shrink-0">
                        <div className="aspect-[2/3] rounded-3xl overflow-hidden border border-white/10 shadow-2xl">
                            {person.profile_path ? (
                                <img
                                    src={`https://image.tmdb.org/t/p/h632${person.profile_path}`}
                                    alt={person.name}
                                    className="w-full h-full object-cover"
                                />
                            ) : (
                                <div className="w-full h-full flex items-center justify-center bg-gray-900">
                                    <svg className="w-20 h-20 text-gray-800" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1} d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
                                    </svg>
                                </div>
                            )}
                        </div>
                    </div>

                    <div className="space-y-6 flex-1">
                        <div className="space-y-2">
                            <h1 className="text-4xl md:text-6xl font-black tracking-tight">{person.name}</h1>
                            <div className="flex flex-wrap gap-4 text-sm text-gray-400 font-bold uppercase tracking-widest">
                                {person.birthday && <span>Born: {person.birthday}</span>}
                                {person.place_of_birth && <span>• {person.place_of_birth}</span>}
                                {person.known_for_department && <span>• {person.known_for_department}</span>}
                            </div>
                        </div>

                        {person.biography && (
                            <div className="space-y-3">
                                <h2 className="text-lg font-black uppercase tracking-widest text-primary">Biography</h2>
                                <p className="text-gray-400 leading-relaxed text-sm md:text-base max-w-4xl italic">
                                    {person.biography.length > 500
                                        ? `${person.biography.slice(0, 500)}...`
                                        : person.biography}
                                </p>
                            </div>
                        )}
                    </div>
                </div>

                {/* Filmography Section */}
                <div className="space-y-8">
                    <div className="flex items-center gap-4">
                        <div className="w-2 h-8 bg-primary rounded-full"></div>
                        <h2 className="text-2xl md:text-3xl font-black uppercase tracking-tight italic">Filmography</h2>
                        <span className="text-gray-500 font-bold">{credits.length} Titles</span>
                    </div>

                    <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6 gap-6">
                        {credits.map((item) => (
                            <Link
                                key={`${item.id}-${item.media_type}`}
                                to={`/watch/tmdb-${item.media_type}-${item.id}`}
                                className="group space-y-3"
                            >
                                <div className="relative aspect-[2/3] rounded-2xl overflow-hidden border border-white/10 transition-all group-hover:border-primary/50 group-hover:scale-[1.02] group-hover:shadow-[0_0_30px_rgba(229,9,20,0.2)]">
                                    {item.poster_path ? (
                                        <img
                                            src={`https://image.tmdb.org/t/p/w342${item.poster_path}`}
                                            alt={item.title}
                                            className="w-full h-full object-cover transition-transform duration-500 group-hover:scale-110"
                                            loading="lazy"
                                        />
                                    ) : (
                                        <div className="w-full h-full flex items-center justify-center bg-gray-900 text-gray-700 font-black text-xs p-4 text-center">
                                            {item.title}
                                        </div>
                                    )}
                                    <div className="absolute top-2 right-2 bg-black/60 backdrop-blur-md px-2 py-1 rounded text-[10px] font-black uppercase tracking-tighter border border-white/10">
                                        {item.media_type === 'tv' ? 'Series' : 'Movie'}
                                    </div>
                                    {item.vote_average > 0 && (
                                        <div className="absolute bottom-2 left-2 bg-yellow-500 text-black px-1.5 py-0.5 rounded text-[10px] font-black italic">
                                            ★ {item.vote_average.toFixed(1)}
                                        </div>
                                    )}
                                </div>
                                <div className="space-y-1">
                                    <h3 className="text-sm font-bold truncate group-hover:text-primary transition-colors">{item.title}</h3>
                                    {item.character && (
                                        <p className="text-[11px] text-gray-500 truncate italic font-medium">as {item.character}</p>
                                    )}
                                    <p className="text-[10px] text-gray-600 font-bold">{item.release_date?.split('-')[0] || 'TBA'}</p>
                                </div>
                            </Link>
                        ))}
                    </div>
                </div>
            </div>
        </div>
    );
};
