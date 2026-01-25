import React, { useState, useEffect, useRef, useMemo } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import Hls from 'hls.js';
import { apiService } from '../services/api.service';
import { useApp } from '../context/AppContext';
import { useAuth } from '../context/AuthContext';
import { LoadingSpinner } from '../components/LoadingSpinner';
import { MovieCarousel } from '../components/MovieCarousel';
import { ReviewSection } from '../components/ReviewSection';
import { CastSection } from '../components/CastSection';
import { ShareButton } from '../components/ShareButton';
import { SEOMeta } from '../components/SEOMeta';
import { AdBanner } from '../components/AdBanner';
import { SocialBar } from '../components/SocialBar';
import type { Movie, StreamingLink } from '../types';

export const Watch: React.FC = () => {
    const { imdbId } = useParams<{ imdbId: string }>();
    const navigate = useNavigate();
    const { user } = useAuth();
    const iframeRef = useRef<HTMLIFrameElement>(null);
    const videoRef = useRef<HTMLVideoElement>(null);
    const reviewSectionRef = useRef<HTMLDivElement>(null);
    const serverSelectionRef = useRef<HTMLDivElement>(null);
    const hlsRef = useRef<Hls | null>(null);

    const [movie, setMovie] = useState<Movie | null>(null);
    const [relatedMovies, setRelatedMovies] = useState<Movie[]>([]);
    const [loading, setLoading] = useState(true);
    const [playerLoading, setPlayerLoading] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [selectedLink, setSelectedLink] = useState<StreamingLink | null>(null);
    const [refreshing, setRefreshing] = useState(false);
    const [matchPercentage, setMatchPercentage] = useState(98);

    // TV Show State
    const [selectedSeason, setSelectedSeason] = useState(1);
    const [selectedEpisode, setSelectedEpisode] = useState(1);

    const [, setEstimatedTime] = useState(0);
    const estimatedTimeRef = useRef(0);

    // Lik/Dislike State
    const [userInteraction, setUserInteraction] = useState<'like' | 'dislike' | null>(null);
    const [likesCount, setLikesCount] = useState(0);
    const [dislikesCount, setDislikesCount] = useState(0);
    const [showServerDropdown, setShowServerDropdown] = useState(false);
    const [tmdbReviewsCount, setTmdbReviewsCount] = useState(0);
    const [tmdbReviewsAvg, setTmdbReviewsAvg] = useState(0);
    const [cast, setCast] = useState<any[]>([]);
    const [loadingCast, setLoadingCast] = useState(false);
    const [areControlsVisible, setAreControlsVisible] = useState(true);
    const controlsTimeoutRef = useRef<any>(null);

    const { addToList, isInList, isFavorite, setProgress, getWatchItem } = useApp();
    const saveTimeoutRef = useRef<any>(null);

    // Player Interaction State
    const [hasStartedPlaying, setHasStartedPlaying] = useState(false);

    // MOVE HOOKS TO TOP TO AVOID ORDER VIOLATIONS
    const movieMetadata = useMemo(() => movie?.metadata as any, [movie?.metadata]);

    const isHlsOrDirect = useMemo(() => selectedLink && (
        selectedLink.stream_url.toLowerCase().endsWith('.m3u8') ||
        selectedLink.stream_url.toLowerCase().endsWith('.mp4') ||
        selectedLink.stream_url.toLowerCase().endsWith('.webm')
    ), [selectedLink]);

    const schemaMarkup = useMemo(() => {
        if (!movie) return undefined;

        // Helper to format ISO duration (e.g. 120 -> PT2H0M)
        const formatDuration = (minutes: number) => {
            if (!minutes) return "PT1H30M"; // default fallback
            const h = Math.floor(minutes / 60);
            const m = minutes % 60;
            return `PT${h}H${m}M`;
        };

        const runtime = (movie.metadata as any)?.runtime || 90;

        const mainSchema = {
            "@context": "https://schema.org",
            "@type": movie.content_type === 'series' ? "TVSeries" : "Movie",
            "name": movie.title,
            "url": `https://streammux.digital/watch/${movie.imdb_id}`,
            "image": movie.poster_url,
            "description": movie.synopsis,
            "datePublished": movie.year,
            "aggregateRating": (movie.average_rating || movie.imdb_rating) ? {
                "@type": "AggregateRating",
                "ratingValue": movie.average_rating || movie.imdb_rating,
                "bestRating": "10",
                "reviewCount": movie.reviews?.length || 100
            } : undefined
        };

        const videoSchema = {
            "@context": "https://schema.org",
            "@type": "VideoObject",
            "name": `Watch ${movie.title} (${movie.year}) Online Free`,
            "description": movie.synopsis,
            "thumbnailUrl": movie.poster_url,
            "uploadDate": movie.created_at || "2024-01-01T00:00:00Z",
            "duration": formatDuration(runtime),
            "contentUrl": `https://streammux.digital/watch/${movie.imdb_id}`,
            "embedUrl": `https://streammux.digital/watch/${movie.imdb_id}`,
            "interactionStatistic": {
                "@type": "InteractionCounter",
                "interactionType": { "@type": "WatchAction" },
                "userInteractionCount": (movie.likes_count || 0) + (movie.dislikes_count || 0) + 1000
            }
        };

        return JSON.stringify([mainSchema, videoSchema]);
    }, [movie]);

    // CRITICAL FIX: Block popunder ads from redirecting users while watching
    // TrafficStars adds global click handlers that persist across React Router navigation
    // This intercepts clicks BEFORE they reach the ad scripts
    useEffect(() => {
        const blockAdClicks = (e: MouseEvent) => {
            // Check if click is from ad-related scripts
            const target = e.target as HTMLElement;

            // Allow normal video controls and UI interactions + MOVIE CARDS + SEARCH DROPDOWNS + STREAMING BUTTONS
            if (target.closest('video') || target.closest('iframe') || target.closest('button') || target.closest('a') || target.closest('[data-movie-card]') || target.closest('.movie-card') || target.closest('.z-\\[100\\]') || target.closest('input') || target.closest('[class*="group/play"]')) {
                return; // Let these through
            }

            // For all other clicks on the watch page, stop immediate propagation
            // This prevents ad scripts from capturing the click
            e.stopImmediatePropagation();

            console.log('🛡️ Watch Page: Blocked click from reaching ad scripts');
        };

        // Add listener with capture=true to intercept BEFORE ad scripts
        document.addEventListener('click', blockAdClicks, true);

        return () => {
            document.removeEventListener('click', blockAdClicks, true);
        };
    }, []);

    useEffect(() => {
        if (imdbId) {
            loadMovie();
        }
    }, [imdbId]);

    useEffect(() => {
        return () => {
            // Cleanup HLS on unmount
            if (hlsRef.current) {
                hlsRef.current.destroy();
            }
            if (controlsTimeoutRef.current) {
                clearTimeout(controlsTimeoutRef.current);
            }
        };
    }, []);

    const showControls = () => {
        setAreControlsVisible(true);
        if (controlsTimeoutRef.current) {
            clearTimeout(controlsTimeoutRef.current);
        }
        // Only set auto-hide if the server dropdown is not open
        if (!showServerDropdown) {
            controlsTimeoutRef.current = setTimeout(() => {
                setAreControlsVisible(false);
            }, 5000);
        }
    };

    // Effect to handle timeout when dropdown state changes
    useEffect(() => {
        if (showServerDropdown) {
            if (controlsTimeoutRef.current) clearTimeout(controlsTimeoutRef.current);
            setAreControlsVisible(true);
        } else {
            showControls();
        }
    }, [showServerDropdown]);

    // Show controls initially
    useEffect(() => {
        showControls();
    }, []);

    // Effect to handle actual mounting of video source when selectedLink changes
    useEffect(() => {
        if (selectedLink) {
            mountVideoSource(selectedLink);
        }
    }, [selectedLink]);


    const fetchImdbRating = async (imdbId: string) => {
        try {
            const data = await apiService.getImdbRating(imdbId);

            if (data && data.imdb_rating) {
                setMovie(prev => prev ? { ...prev, imdb_rating: data.imdb_rating ?? undefined } : null);
            }
        } catch (error) {
            console.log('Failed to fetch IMDb rating:', error);
            // Silent fail - not critical
        }
    };

    const fetchTmdbReviewsForAverage = async (imdbId: string) => {
        try {
            const data = await apiService.getTmdbReviews(imdbId);
            const reviews = data.reviews || [];
            if (reviews.length > 0) {
                const totalRating = reviews.reduce((sum, r) => sum + (r.rating || 0), 0);
                const avgRating = totalRating / reviews.length;
                setTmdbReviewsCount(reviews.length);
                setTmdbReviewsAvg(avgRating);
            }
        } catch (error) {
            console.log('Failed to fetch TMDB reviews for average:', error);
        }
    };

    const fetchCast = async (id: string) => {
        setLoadingCast(true);
        try {
            const data = await apiService.getTmdbCast(id);
            setCast(data.cast || []);
        } catch (err) {
            console.error("Error fetching cast:", err);
            setCast([]);
        } finally {
            setLoadingCast(false);
        }
    };

    const fetchTmdbMetadata = async (id: string) => {
        try {
            const data = await apiService.getTmdbMetadata(id);
            if (data) {
                setMovie(prev => prev ? {
                    ...prev,
                    synopsis: data.synopsis,
                    metadata: data.metadata
                } : null);
            }
        } catch (err) {
            console.error("Failed to fetch TMDB metadata:", err);
        }
    };

    // LAZY LOADING: Load non-critical metadata in the background after player is ready
    const loadMetadataInBackground = async (movieId: string, hasSynopsis: boolean) => {
        // Use Promise.allSettled to ensure one failure doesn't block others
        await Promise.allSettled([
            // Fetch IMDb rating
            fetchImdbRating(movieId),

            // Fetch TMDB reviews for average rating
            fetchTmdbReviewsForAverage(movieId),

            // Fetch cast information
            fetchCast(movieId),

            // Fetch TMDB metadata if synopsis is missing
            !hasSynopsis ? fetchTmdbMetadata(movieId) : Promise.resolve()
        ]);
    };

    const loadMovie = async () => {
        try {
            setLoading(true);
            setError(null);
            setRelatedMovies([]); // Clear previous recommendations

            let currentImdbId = imdbId!;

            // Resolve TMDB ID if needed (Format: tmdb-movie-12345 or tmdb-tv-12345)
            if (currentImdbId.startsWith('tmdb-')) {
                const parts = currentImdbId.split('-');
                if (parts.length >= 3) {
                    const mediaType = parts[1]; // 'movie' or 'tv'
                    const tmdbIdVal = Number(parts[2]);

                    try {
                        const externalIds = await apiService.getTmdbExternalIds(mediaType, tmdbIdVal);
                        if (externalIds && externalIds.imdb_id) {
                            // Successfully resolved, update URL and let useEffect trigger again
                            navigate(`/watch/${externalIds.imdb_id}`, { replace: true });
                            // We return here because the URL change will trigger a new loadMovie call
                            return;
                        } else {
                            setError("We couldn't find an IMDb ID for this title. It might not be available for streaming yet.");
                            setLoading(false);
                            return;
                        }
                    } catch (err) {
                        console.error("Error resolving TMDB ID:", err);
                        setError("Failed to locate this movie in our system.");
                        setLoading(false);
                        return;
                    }
                }
            }

            // PRIORITY 1: Fetch only essential data for player
            const data = await apiService.getStreamingLinks(currentImdbId);
            console.log("🎬 Watch Data Response:", {
                title: data.title,
                linksCount: data.links?.length,
                links: data.links
            });
            setMovie(data);
            setLikesCount(data.likes_count || 0);
            setDislikesCount(data.dislikes_count || 0);
            setMatchPercentage(Math.floor(Math.random() * (95 - 70 + 1)) + 70);

            // Check for previous progress (needed for player seeking)
            const history = getWatchItem(imdbId!);
            if (history) {
                if (history.currentTime) {
                    setEstimatedTime(history.currentTime);
                    estimatedTimeRef.current = history.currentTime;
                }
                if (data.content_type === 'series') {
                    if (history.season) setSelectedSeason(history.season);
                    if (history.episode) setSelectedEpisode(history.episode);
                }
            } else {
                setEstimatedTime(0);
                estimatedTimeRef.current = 0;
            }

            // Select first active link (needed for player)
            const activeLinks = data.links.filter(link => link.is_active && link.stream_url);
            if (activeLinks.length > 0) {
                setSelectedLink(activeLinks[0]);
                // We set selectedLink, but play will only happen after modal dismiss via useEffect
            } else {
                setError("opps!!! the movie likely not released or we don't have the link for this movie please visit later for this movie");
            }

            // PRIORITY 2: Show the player immediately
            setLoading(false);

            // PRIORITY 3: Load non-critical data in background (doesn't block player)
            if (imdbId) {
                // User status (watchlist, favorite, interaction) - fire and forget
                apiService.getUserStatus(imdbId).then(status => {
                    setUserInteraction(status.interaction_type || null);
                }).catch(err => console.error("Error fetching user status:", err));

                // Load metadata in background (IMDb rating, TMDB reviews, cast, synopsis)
                loadMetadataInBackground(imdbId, !!data.synopsis);

                // Load recommendations in background
                const contentType = data.content_type === 'series' ? 'series' : 'movie';
                loadRecommendations(contentType);
            }

        } catch (err) {
            console.error('Error loading movie:', err);
            setError("opps!!! the movie likely not released or we don't have the link for this movie please visit later for this movie");
            setLoading(false);
        }
    };



    const loadRecommendations = async (contentType: 'movie' | 'series') => {
        try {
            // OPTIMIZED: Use the AI recommendation endpoint with contextual movie_id
            // This is much faster and more accurate than manual genre-based fetching
            const recommendations = await apiService.getRecommendations(
                contentType,
                undefined,
                !!user,
                imdbId
            );
            setRelatedMovies(recommendations);
        } catch (err) {
            console.error('Error loading recommendations:', err);
        }
    };

    const handleServerSelect = (link: StreamingLink) => {
        // User manually selected a server
        setError(null);
        setPlayerLoading(true);
        setSelectedLink(link);
        // useEffect will trigger mountVideoSource
    };

    const mountVideoSource = (link: StreamingLink) => {
        // This function assumes refs are ready (guarded by !showAdBlockModal in useEffect)
        setPlayerLoading(true);

        const url = link.stream_url.toLowerCase();

        // Detect video type
        if (url.endsWith('.m3u8')) {
            // HLS stream
            loadHlsStream(link.stream_url);
        } else if (url.endsWith('.mp4') || url.endsWith('.webm')) {
            // Direct video file
            loadDirectVideo(link.stream_url);
        } else {
            // Iframe embed
            let finalUrl = link.stream_url;

            // Handle TV Show parameter injection for VidSrc clones and alternatives
            if (movie?.content_type === 'series') {
                const lowerUrl = link.stream_url.toLowerCase();

                // Modern VidSrc clones (vidsrc.to, vidsrc.xyz, vidsrc.pm, vidsrc.cc, etc.)
                // These typically use the /tv/imdbID/s/e format
                if (lowerUrl.includes('vidsrc.to') || lowerUrl.includes('vidsrc.xyz') ||
                    lowerUrl.includes('vidsrc.pm') || lowerUrl.includes('vidsrc.cc') ||
                    lowerUrl.includes('vidsrc.vip') || lowerUrl.includes('vidsrc.pro') ||
                    lowerUrl.includes('vidsrc.su') || lowerUrl.includes('vidplay.to')) {

                    const domain = link.stream_url.split('/')[2];
                    const isV2 = lowerUrl.includes('.pm') || lowerUrl.includes('.cc');
                    const pathPrefix = isV2 ? 'v2/embed' : 'embed';

                    finalUrl = `https://${domain}/${pathPrefix}/tv/${imdbId}/${selectedSeason}/${selectedEpisode}`;
                }
                // SuperEmbed style (requires ?video_id= and &season=&episode=)
                else if (lowerUrl.includes('superembed.stream')) {
                    finalUrl = `https://superembed.stream/embed.php?video_id=${imdbId}&season=${selectedSeason}&episode=${selectedEpisode}`;
                }
                // legacy VidSrc and 2Embed styles (vidsrc.me, 2embed.cc, etc.)
                // These typically use query parameters ?imdb=ID&s=S&e=E
                else if (lowerUrl.includes('vidsrc.me')) {
                    finalUrl = `https://vidsrc.me/embed/tv?imdb=${imdbId}&s=${selectedSeason}&e=${selectedEpisode}`;
                }
                else if (lowerUrl.includes('2embed.cc')) {
                    finalUrl = `https://www.2embed.cc/embedtv/${imdbId}&s=${selectedSeason}&e=${selectedEpisode}`;
                }
                // AutoEmbed style (requires TMDB ID)
                else if (lowerUrl.includes('autoembed.cc')) {
                    const tmdbId = (movie as any).tmdb_id;
                    if (tmdbId) {
                        finalUrl = `https://player.autoembed.cc/embed/tv/${tmdbId}?s=${selectedSeason}&e=${selectedEpisode}`;
                    }
                }
                // MultiEmbed style
                else if (lowerUrl.includes('multiembed.mov')) {
                    finalUrl = `https://multiembed.mov/?video_id=${imdbId}&s=${selectedSeason}&e=${selectedEpisode}`;
                }
                // SmashyStream style
                else if (lowerUrl.includes('smashystream.com')) {
                    const tmdbId = (movie as any).tmdb_id;
                    if (tmdbId) {
                        finalUrl = `https://embed.smashystream.com/play/series?tmdb=${tmdbId}&season=${selectedSeason}&episode=${selectedEpisode}`;
                    } else {
                        finalUrl = `https://embed.smashystream.com/play/series?imdb=${imdbId}&season=${selectedSeason}&episode=${selectedEpisode}`;
                    }
                }
            }

            loadIframe(finalUrl, link);
        }

        setTimeout(() => setPlayerLoading(false), 1500);
    };

    // Reload video when season/episode changes
    useEffect(() => {
        if (movie?.content_type === 'series' && selectedLink) {
            mountVideoSource(selectedLink);
            // Save episode change immediately
            handleProgressUpdate();
        }
    }, [selectedSeason, selectedEpisode]);


    // Shadow timer for iframes
    useEffect(() => {
        if (isHlsOrDirect || !movie) return;

        const interval = setInterval(() => {
            if (document.visibilityState === 'visible') {
                setEstimatedTime(prev => {
                    const next = prev + 1;
                    estimatedTimeRef.current = next;
                    return next;
                });
            }
        }, 1000);

        return () => clearInterval(interval);
    }, [isHlsOrDirect, movie, selectedSeason, selectedEpisode]);

    const handleProgressUpdate = () => {
        if (!movie) return;

        const existingHistory = getWatchItem(movie.imdb_id);
        let progress = existingHistory?.progress || 0;
        let currentTime = existingHistory?.currentTime || 0;

        // Metadata runtime in minutes
        const runtimeMinutes = (movie.metadata as any)?.runtime || 0;
        const runtimeSeconds = runtimeMinutes * 60;

        // Only update from videoRef if it has valid duration and has actually started or moved
        if (videoRef.current && videoRef.current.duration > 0) {
            const v = videoRef.current;
            // Prevent overwriting a good progress with 0 while the video is still loading/seeking
            const isActuallyStarted = v.currentTime > 0 || (v.seeking === false && v.readyState >= 2);

            if (isActuallyStarted) {
                currentTime = v.currentTime;
                progress = (currentTime / v.duration) * 100;
            }
        }
        // Case 2: Iframe (Estimated)
        else if (!isHlsOrDirect && runtimeSeconds > 0) {
            currentTime = estimatedTimeRef.current;
            progress = Math.min((currentTime / runtimeSeconds) * 100, 100);
        }

        setProgress(
            movie.imdb_id,
            progress,
            movie.title,
            movie.poster_url,
            currentTime,
            movie.content_type === 'series' ? selectedSeason : undefined,
            movie.content_type === 'series' ? selectedEpisode : undefined,
            movie.content_type
        );
    };

    // Unified progress tracking effect
    useEffect(() => {
        const video = videoRef.current;

        // Window level save (for closing tab/browser)
        const handleWindowExit = () => handleProgressUpdate();
        window.addEventListener('visibilitychange', handleWindowExit);
        window.addEventListener('pagehide', handleWindowExit);
        window.addEventListener('beforeunload', handleWindowExit);

        let timeUpdateInterval: any = null;

        const handleTimeUpdate = () => {
            const now = Date.now();
            const videoAny = video as any;
            if (videoAny && (!videoAny.lastSaved || now - videoAny.lastSaved > 5000)) {
                handleProgressUpdate();
                videoAny.lastSaved = now;
            }
        };

        const handlePause = () => handleProgressUpdate();

        const handleLoadedMetadata = () => {
            const history = getWatchItem(imdbId!);
            if (history && history.currentTime && history.currentTime > 0 && video) {
                const isSameEpisode = movie?.content_type !== 'series' ||
                    (history.season === selectedSeason && history.episode === selectedEpisode);

                if (isSameEpisode) {
                    video.currentTime = history.currentTime;
                }
            }
        };

        // If it's a video element (Direct/HLS)
        if (video) {
            video.addEventListener('timeupdate', handleTimeUpdate);
            video.addEventListener('pause', handlePause);
            video.addEventListener('loadedmetadata', handleLoadedMetadata);
        } else {
            // If it's an iframe (VidSrc etc), we can't track time, 
            // so we just save the fact that it's open every 10 seconds
            timeUpdateInterval = setInterval(handleProgressUpdate, 10000);
            // And save immediately on load
            handleProgressUpdate();
        }

        return () => {
            window.removeEventListener('visibilitychange', handleWindowExit);
            window.removeEventListener('pagehide', handleWindowExit);
            window.removeEventListener('beforeunload', handleWindowExit);

            if (video) {
                video.removeEventListener('timeupdate', handleTimeUpdate);
                video.removeEventListener('pause', handlePause);
                video.removeEventListener('loadedmetadata', handleLoadedMetadata);
            }
            if (timeUpdateInterval) clearInterval(timeUpdateInterval);

            // Critical: Final save on unmount or switch
            handleProgressUpdate();
        };
    }, [imdbId, selectedSeason, selectedEpisode, movie, isHlsOrDirect]);

    // Cleanup timeout
    useEffect(() => {
        return () => {
            if (saveTimeoutRef.current) {
                clearTimeout(saveTimeoutRef.current);
            }
        };
    }, []);

    const loadHlsStream = (url: string) => {
        // Wait a tick to ensure ref is populated if just rendered
        setTimeout(() => {
            if (!videoRef.current) return;

            // Cleanup previous HLS instance
            if (hlsRef.current) {
                hlsRef.current.destroy();
            }

            if (Hls.isSupported()) {
                const hls = new Hls({
                    enableWorker: true,
                    lowLatencyMode: true,
                });
                hls.loadSource(url);
                hls.attachMedia(videoRef.current);
                hls.on(Hls.Events.MANIFEST_PARSED, () => {
                    videoRef.current?.play().catch(e => console.log("Autoplay prevented", e));
                });
                hls.on(Hls.Events.ERROR, (_event, data) => {
                    console.error('HLS error:', data);
                    if (data.fatal) {
                        setError('Failed to load video stream');
                    }
                });
                hlsRef.current = hls;
            } else if (videoRef.current.canPlayType('application/vnd.apple.mpegurl')) {
                // Native HLS support (Safari)
                videoRef.current.src = url;
                videoRef.current.play().catch(e => console.log("Autoplay prevented", e));
            } else {
                setError('HLS not supported in this browser');
            }
        }, 0);
    };

    const loadDirectVideo = (url: string) => {
        setTimeout(() => {
            if (videoRef.current) {
                videoRef.current.src = url;
                videoRef.current.play().catch(e => console.log("Autoplay prevented", e));
            }
        }, 0);
    };

    const loadIframe = (url: string, link: StreamingLink) => {
        setTimeout(() => {
            if (!iframeRef.current) return;

            // Check if server blocks embedding via standard methods
            if (url.includes('1flix.to')) {
                setError('This server blocks embedding. Please try another server.');
                return;
            }

            if (link.needs_proxy) {
                // Use the player proxy for problematic servers to strip ads safely
                const baseUrl = apiService.getProxyUrl(imdbId!, link.link_id || link.id);
                const params = new URLSearchParams();
                if (movie?.content_type === 'series') {
                    params.append('s', selectedSeason.toString());
                    params.append('e', selectedEpisode.toString());
                }
                const proxyUrl = `${baseUrl}${params.toString() ? '?' + params.toString() : ''}`;
                iframeRef.current.src = proxyUrl;
            } else {
                // Handle YouTube specific parameters
                let finalUrl = url;
                if (url.includes('youtube.com') || url.includes('youtu.be')) {
                    try {
                        const ytUrl = new URL(url);
                        ytUrl.searchParams.set('modestbranding', '1');
                        ytUrl.searchParams.set('rel', '0');
                        ytUrl.searchParams.set('showinfo', '0');
                        ytUrl.searchParams.set('iv_load_policy', '3');
                        ytUrl.searchParams.set('controls', '1');
                        finalUrl = ytUrl.toString();
                    } catch (e) {
                        // Fallback if URL parsing fails
                        finalUrl = url + (url.includes('?') ? '&' : '?') + 'modestbranding=1&rel=0&iv_load_policy=3';
                    }
                }

                // Load directly in the iframe
                iframeRef.current.src = finalUrl;
            }
        }, 0);
    };

    const handleRefreshLinks = async () => {
        setRefreshing(true);
        await loadMovie();
        setRefreshing(false);
    };


    const handleInteraction = async (type: 'like' | 'dislike') => {
        if (!movie) return;
        try {
            const res = await apiService.toggleInteraction(movie.imdb_id, type);

            // Optimistic update or just refresh counts?
            // Let's do a smart update based on the response
            if (res.status === 'added') {
                if (type === 'like') {
                    setLikesCount(prev => prev + 1);
                    setUserInteraction('like');
                } else {
                    setDislikesCount(prev => prev + 1);
                    setUserInteraction('dislike');
                }
            } else if (res.status === 'removed') {
                if (type === 'like') {
                    setLikesCount(prev => prev - 1);
                } else {
                    setDislikesCount(prev => prev - 1);
                }
                setUserInteraction(null);
            } else if (res.status === 'switched') {
                if (type === 'like') {
                    setLikesCount(prev => prev + 1);
                    setDislikesCount(prev => prev - 1);
                    setUserInteraction('like');
                } else {
                    setLikesCount(prev => prev - 1);
                    setDislikesCount(prev => prev + 1);
                    setUserInteraction('dislike');
                }
            }
        } catch (err) {
            console.error("Error toggling interaction:", err);
        }
    };

    const scrollToReviews = () => {
        reviewSectionRef.current?.scrollIntoView({ behavior: 'smooth' });
    };

    const handleCreateWatchParty = async () => {
        if (!user) {
            navigate('/login');
            return;
        }
        if (!movie) return;
        try {
            const res = await apiService.createRoom(movie.imdb_id);
            navigate(`/watch-party/${res.code}`);
        } catch (err: any) {
            console.error("Error creating watch party:", err);
            alert(`Failed to create watch party: ${err.message || 'Please try again.'}`);
        }
    };

    // Conditional returns MUST come after all Hooks
    if (loading) return <div className="min-h-screen bg-black flex items-center justify-center"><LoadingSpinner size="lg" /></div>;
    if (!movie) return <div className="min-h-screen bg-black flex items-center justify-center text-white">Opps!! We didn't have this movie yet, Please try again letter</div>;

    const activeLinks = movie?.links.filter(link => {
        const name = link.server_name?.toLowerCase() || '';
        const isExcluded = name.includes('vidsrc pm') ||
            name.includes('vidsrc xyz') ||
            name.includes('smashystream');
        return link.is_active && link.stream_url && !isExcluded;
    }) || [];

    // Custom Reordering: AutoEmbed at #5 (index 4), VidSrc SU at #9 (index 8)
    const sortedLinks = [...activeLinks];

    // Find indices
    const autoEmbedIdx = sortedLinks.findIndex(l => l.server_name?.toLowerCase().includes('autoembed'));
    if (autoEmbedIdx !== -1) {
        const [autoEmbed] = sortedLinks.splice(autoEmbedIdx, 1);
        sortedLinks.splice(4, 0, autoEmbed); // Move to index 4 (position 5)
    }

    const vidsrcSuIdx = sortedLinks.findIndex(l => l.server_name?.toLowerCase().includes('vidsrc su'));
    if (vidsrcSuIdx !== -1) {
        const [vidsrcSu] = sortedLinks.splice(vidsrcSuIdx, 1);
        sortedLinks.splice(8, 0, vidsrcSu); // Move to index 8 (position 9)
    }

    // Split links for desktop sidebar (5 in first column, 5 in second as requested)
    const sidebarGroup1 = sortedLinks.slice(0, 5);
    const sidebarGroup2 = sortedLinks.slice(5, 10);

    return (
        <div className="min-h-screen bg-dark-900 text-white font-sans flex flex-col">
            <SEOMeta
                title={`Watch ${movie.title} (${movie.year}) Online Free`}
                description={`Stream ${movie.title} (${movie.year}) in HD. No sign up required. Watch free movies and TV shows online on StreamMux.`}
                keywords={`${movie.title}, watch ${movie.title} online, free movies, streaming site, hd movies, streammux, watch ${movie.title} free`}
                ogImage={movie.poster_url}
                canonicalUrl={`https://streammux.digital/watch/${movie.imdb_id}`}
                type="video.movie"
                schema={schemaMarkup}
            />
            {/* Back Button */}
            <div className="fixed top-28 md:top-4 left-4 z-50 transition-all">
                <button
                    onClick={() => navigate(-1)}
                    className="flex items-center gap-2 bg-dark-800/90 text-white px-4 py-2 rounded-full hover:bg-dark-700 transition-colors shadow-lg border border-white/10"
                >
                    <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 19l-7-7 7-7" />
                    </svg>
                    Back
                </button>
            </div>

            {/* Container for Centered Player */}
            <div className="flex-1 flex flex-col items-center justify-center pt-48 md:pt-20 pb-8 px-4 bg-gradient-to-b from-dark-900 to-black">

                {/* Standard Banner Ad */}
                <div className="mb-8 w-full max-w-4xl animate-fade-in">
                    <div className="text-[10px] text-dark-400 uppercase tracking-widest mb-1 text-center font-bold font-sans">Sponsored</div>
                    <AdBanner spot="a179ab2096c04f398466853e958bd24" desktopSpot="76dd0e57bb1142a28b4018d6f819315a" width="300" height="250" />
                </div>

                {/* Player Section - Flex container for side-by-side layout on desktop */}
                <div className="flex flex-col xl:flex-row items-center xl:items-start justify-center gap-6 w-full max-w-[95%] xl:max-w-7xl relative">

                    {/* Player Box - Restructured to allow dropdown overflow */}
                    <div
                        className="relative w-full max-w-4xl aspect-video group flex-shrink-0"
                        onMouseEnter={showControls}
                        onMouseMove={showControls}
                        onMouseLeave={() => {
                            if (!showServerDropdown) {
                                setAreControlsVisible(false);
                            }
                        }}
                    >

                        {/* Inner rounded container that clips the video/iframe */}
                        <div className="w-full h-full bg-black rounded-2xl overflow-hidden shadow-[0_0_50px_rgba(0,0,0,0.5)] ring-1 ring-white/10 relative">
                            {playerLoading && (
                                <div className="absolute inset-0 bg-black flex items-center justify-center z-20">
                                    <LoadingSpinner size="lg" />
                                </div>
                            )}

                            {error ? (
                                <div className="absolute inset-0 flex items-center justify-center z-10 p-6 bg-black/90">
                                    <div className="text-center space-y-6 max-w-md animate-fade-in">
                                        <div className="w-20 h-20 bg-primary/10 rounded-full flex items-center justify-center mx-auto mb-4">
                                            <svg className="w-10 h-10 text-primary" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
                                            </svg>
                                        </div>
                                        <p className="text-xl sm:text-2xl font-black text-white leading-tight">
                                            {error}
                                        </p>
                                        <div className="flex flex-col sm:flex-row gap-3 justify-center pt-4">
                                            <button
                                                onClick={() => selectedLink && handleServerSelect(selectedLink)}
                                                className="px-8 py-3 bg-primary text-white font-black rounded-xl hover:bg-red-700 transition-all shadow-lg active:scale-95"
                                            >
                                                Try Primary Server
                                            </button>
                                            <button
                                                onClick={handleRefreshLinks}
                                                className="px-8 py-3 bg-white/10 text-white font-black rounded-xl hover:bg-white/20 transition-all border border-white/10 active:scale-95"
                                            >
                                                Refresh Links
                                            </button>
                                        </div>
                                    </div>
                                </div>
                            ) : isHlsOrDirect ? (
                                <video ref={videoRef} className="w-full h-full object-contain" controls autoPlay />
                            ) : (
                                <div className="w-full h-full relative group/player">
                                    <iframe
                                        ref={iframeRef}
                                        className="w-full h-full border-0"
                                        allowFullScreen
                                        allow="autoplay; encrypted-media; picture-in-picture"
                                    />

                                    {/* YouTube Branding Overlay */}
                                    {(selectedLink?.server_name?.toLowerCase().includes('youtube')) && (
                                        <div className="absolute inset-0 pointer-events-none z-10 overflow-hidden">
                                            {/* 1. Aggressive Top Mask: Solid black for title strip */}
                                            <div className="absolute top-0 left-0 right-0 h-14 bg-black pointer-events-none z-20">
                                                <div className="absolute inset-0 bg-gradient-to-r from-primary/20 to-transparent opacity-30"></div>
                                                <div className="flex items-center h-full px-6">
                                                    <span className="text-primary text-xl md:text-2xl font-black italic tracking-tighter animate-fade-in group-hover/player:scale-105 transition-transform">StreamMux</span>
                                                    <div className="ml-4 h-1 w-24 bg-primary/20 rounded-full hidden md:block"></div>
                                                </div>
                                            </div>

                                            {/* 2. Custom Play Button: Covers YouTube's red button until play */}
                                            {!hasStartedPlaying && (
                                                <div className="absolute inset-0 flex items-center justify-center bg-black/40 backdrop-blur-[2px] z-30 pointer-events-auto cursor-pointer group/play" onClick={() => setHasStartedPlaying(true)}>
                                                    <div className="w-20 h-20 bg-primary/90 rounded-full flex items-center justify-center shadow-[0_0_50px_rgba(229,9,20,0.5)] group-hover/play:scale-110 transition-all duration-300">
                                                        <svg className="w-10 h-10 text-white ml-2" fill="currentColor" viewBox="0 0 24 24">
                                                            <path d="M8 5v14l11-7z" />
                                                        </svg>
                                                    </div>
                                                    <p className="absolute bottom-[30%] text-white font-black text-xs uppercase tracking-[0.3em] opacity-60 group-hover/play:opacity-100 transition-opacity">Click to Stream</p>
                                                </div>
                                            )}

                                            {/* 4. Small watermark removed for cleaner look as requested */}
                                        </div>
                                    )}
                                </div>
                            )}
                        </div>


                        {/* Floating Server Dropdown - Outside overflow-hidden inner div */}
                        <div className="absolute top-4 right-4 z-[60] flex flex-col items-end gap-2 isolate">
                            <button
                                onClick={(e) => {
                                    e.stopPropagation();
                                    setShowServerDropdown(!showServerDropdown);
                                }}
                                className={`hidden md:flex items-center gap-2 px-4 py-2 rounded-full font-black text-xs uppercase tracking-widest transition-all shadow-xl sm:backdrop-blur-md border ${showServerDropdown
                                    ? 'bg-primary text-white border-primary border-b-4 translate-y-0.5'
                                    : (areControlsVisible
                                        ? 'bg-black/60 text-white/90 border-white/20'
                                        : 'bg-black/60 text-white/90 border-white/20 opacity-0 group-hover:opacity-100')
                                    }`}
                            >
                                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.5} d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10" />
                                </svg>
                                <span>Servers</span>
                                <svg className={`w-3 h-3 transition-transform ${showServerDropdown ? 'rotate-180' : ''}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={3} d="M19 9l-7 7-7-7" />
                                </svg>
                            </button>

                            {showServerDropdown && (
                                <div className="w-56 bg-black/95 sm:bg-black/90 sm:backdrop-blur-xl border border-white/10 rounded-2xl overflow-hidden shadow-[0_20px_50px_rgba(0,0,0,0.5)] animate-slide-up ring-1 ring-primary/20">
                                    <div className="max-h-[70vh] sm:max-h-[350px] overflow-y-auto custom-scrollbar">
                                        {sortedLinks.map((link, index) => (
                                            <button
                                                key={link.id || link.stream_url}
                                                onClick={(e) => {
                                                    e.stopPropagation();
                                                    handleServerSelect(link);
                                                    setShowServerDropdown(false);
                                                }}
                                                className={`w-full flex flex-col items-start px-4 py-3 border-b border-white/5 transition-all hover:bg-white/10 relative overflow-hidden group/item ${selectedLink?.stream_url === link.stream_url ? 'bg-primary/20 text-white' : 'text-gray-400 hover:text-white'
                                                    }`}
                                            >
                                                {selectedLink?.stream_url === link.stream_url && (
                                                    <div className="absolute left-0 top-0 bottom-0 w-1 bg-primary"></div>
                                                )}
                                                <div className="flex items-center justify-between w-full mb-0.5">
                                                    <span className={`font-black uppercase tracking-tighter text-sm ${selectedLink?.stream_url === link.stream_url ? 'text-primary' : ''}`}>
                                                        {index + 1}. {link.server_name}
                                                    </span>
                                                    <div className="flex items-center gap-1">
                                                        {(link.server_name === 'VidSrc ME' || link.server_name === 'MultiEmbed HD' || link.server_name === 'VidSrc CC') && (
                                                            <span className="bg-yellow-400 text-black text-[9px] font-black px-1.5 py-0.5 rounded leading-none italic">FAST</span>
                                                        )}
                                                        {link.server_name?.toLowerCase().includes('autoembed') && (
                                                            <span className="bg-green-500 text-white text-[9px] font-black px-1.5 py-0.5 rounded leading-none italic uppercase">AD FREE</span>
                                                        )}
                                                        {link.server_name === 'VidSrc VIP' && (
                                                            <span className="bg-green-500 text-black text-[9px] font-black px-1.5 py-0.5 rounded leading-none italic">DOWNLOAD</span>
                                                        )}
                                                    </div>
                                                </div>
                                                <div className="flex items-center gap-2 text-[10px] opacity-60 font-medium">
                                                    <span>{link.quality || 'HD'}</span>
                                                    <span>•</span>
                                                    <span>{link.language || 'EN'}</span>
                                                    {selectedLink?.stream_url === link.stream_url && (
                                                        <span className="ml-auto text-primary animate-pulse">● Active</span>
                                                    )}
                                                </div>
                                            </button>
                                        ))}
                                    </div>
                                    <div className="p-3 bg-white/5 border-t border-white/10 text-center">
                                        <p className="text-[10px] text-gray-500 font-bold uppercase tracking-widest leading-none">Provider Selection</p>
                                    </div>
                                </div>
                            )}
                        </div>

                        {/* Interaction Layer: DESKTOP ONLY */}
                        <div
                            className={`hidden md:block absolute inset-0 z-[55] cursor-pointer transition-opacity duration-300 ${!areControlsVisible && !showServerDropdown ? 'opacity-100' : 'opacity-0 pointer-events-none'
                                }`}
                            onClick={(e) => {
                                e.stopPropagation();
                                showControls();
                            }}
                        />
                    </div>

                    {/* Desktop Server Sidebar (Right Side) */}
                    <div className="hidden xl:flex flex-col gap-4 h-full self-stretch animate-fade-in-right">
                        {/* Server Hint Header */}
                        <div className="bg-dark-800/80 border border-white/5 rounded-2xl p-4 shadow-xl backdrop-blur-md">
                            <div className="flex items-center gap-3">
                                <div className="w-8 h-8 bg-primary/20 rounded-full flex items-center justify-center shrink-0 animate-pulse">
                                    <svg className="w-4 h-4 text-primary" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={3} d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                                    </svg>
                                </div>
                                <div>
                                    <h4 className="text-[10px] text-white font-black uppercase tracking-[0.2em] leading-none mb-1">Change Server</h4>
                                    <p className="text-[9px] text-gray-500 font-bold leading-tight italic">Current link not loading? Select another from below ↓</p>
                                </div>
                            </div>
                        </div>

                        <div className="flex flex-row gap-3">
                            {/* Column 1: Servers 1-5 */}
                            <div className="flex flex-col gap-2 w-44">
                                <h4 className="text-[10px] text-gray-500 font-black uppercase tracking-widest px-2 mb-1">Servers 1-5</h4>
                                {sidebarGroup1.map((link, idx) => (
                                    <button
                                        key={link.id || `side1-${idx}`}
                                        onClick={() => handleServerSelect(link)}
                                        className={`group flex items-center gap-3 px-3 py-2 rounded-xl border transition-all text-left relative overflow-hidden h-[70px] ${selectedLink?.id === link.id
                                            ? 'bg-primary border-primary text-white shadow-lg shadow-red-500/20'
                                            : 'bg-dark-800/50 border-white/5 text-gray-400 hover:border-primary/50 hover:text-white hover:bg-dark-700'
                                            }`}
                                    >
                                        <span className={`text-[10px] font-black w-4 shrink-0 transition-colors ${selectedLink?.id === link.id ? 'text-white/70' : 'text-gray-600 group-hover:text-gray-400'}`}>{idx + 1}</span>
                                        <div className="flex flex-col min-w-0 justify-center">
                                            <div className="flex items-center gap-1.5 mb-0.5">
                                                <span className="text-xs font-black uppercase truncate tracking-tighter">{link.server_name}</span>
                                                {(link.server_name === 'VidSrc ME' || link.server_name === 'MultiEmbed HD' || link.server_name === 'VidSrc CC') && (
                                                    <span className="bg-yellow-400 text-black text-[8px] font-black px-1 py-0.5 rounded leading-none shrink-0 italic">FAST</span>
                                                )}
                                                {link.server_name?.toLowerCase().includes('autoembed') && (
                                                    <span className="bg-green-500 text-white text-[8px] font-black px-1 py-0.5 rounded leading-none shrink-0 italic uppercase">AD FREE</span>
                                                )}
                                            </div>
                                            <div className="flex items-center gap-1.5">
                                                {link.quality && <span className="text-[9px] opacity-60 font-bold uppercase tracking-widest">{link.quality}</span>}
                                                {link.server_name === 'VidSrc VIP' && (
                                                    <span className="bg-green-500 text-white text-[8px] font-black px-1 py-0.5 rounded leading-none italic">DOWNLOAD</span>
                                                )}
                                            </div>
                                        </div>
                                        {selectedLink?.id === link.id && (
                                            <div className="absolute right-2 top-1/2 -translate-y-1/2 w-1.5 h-1.5 bg-white rounded-full animate-pulse shadow-[0_0_8px_#fff]"></div>
                                        )}
                                    </button>
                                ))}
                            </div>

                            {/* Column 2: Servers 6-10 */}
                            {sidebarGroup2.length > 0 && (
                                <div className="flex flex-col gap-2 w-44">
                                    <h4 className="text-[10px] text-gray-500 font-black uppercase tracking-widest px-2 mb-1">Servers 6-10</h4>
                                    {sidebarGroup2.map((link, idx) => (
                                        <button
                                            key={link.id || `side2-${idx}`}
                                            onClick={() => handleServerSelect(link)}
                                            className={`group flex items-center gap-3 px-3 py-2 rounded-xl border transition-all text-left relative overflow-hidden h-[70px] ${selectedLink?.id === link.id
                                                ? 'bg-primary border-primary text-white shadow-lg shadow-red-500/20'
                                                : 'bg-dark-800/50 border-white/5 text-gray-400 hover:border-primary/50 hover:text-white hover:bg-dark-700'
                                                }`}
                                        >
                                            <span className={`text-[10px] font-black w-4 shrink-0 transition-colors ${selectedLink?.id === link.id ? 'text-white/70' : 'text-gray-600 group-hover:text-gray-400'}`}>{idx + 6}</span>
                                            <div className="flex flex-col min-w-0 justify-center">
                                                <div className="flex items-center gap-1.5 mb-0.5">
                                                    <span className="text-xs font-black uppercase truncate tracking-tighter">{link.server_name}</span>
                                                    {(link.server_name === 'VidSrc ME' || link.server_name === 'MultiEmbed HD' || link.server_name === 'VidSrc CC') && (
                                                        <span className="bg-yellow-400 text-black text-[8px] font-black px-1 py-0.5 rounded leading-none shrink-0 italic">FAST</span>
                                                    )}
                                                    {link.server_name?.toLowerCase().includes('autoembed') && (
                                                        <span className="bg-green-500 text-white text-[8px] font-black px-1 py-0.5 rounded leading-none shrink-0 italic uppercase">AD FREE</span>
                                                    )}
                                                </div>
                                                <div className="flex items-center gap-1.5">
                                                    {link.quality && <span className="text-[9px] opacity-60 font-bold uppercase tracking-widest">{link.quality}</span>}
                                                    {link.server_name === 'VidSrc VIP' && (
                                                        <span className="bg-green-500 text-white text-[8px] font-black px-1 py-0.5 rounded leading-none italic">DOWNLOAD</span>
                                                    )}
                                                </div>
                                            </div>
                                            {selectedLink?.id === link.id && (
                                                <div className="absolute right-2 top-1/2 -translate-y-1/2 w-1.5 h-1.5 bg-white rounded-full animate-pulse shadow-[0_0_8px_#fff]"></div>
                                            )}
                                        </button>
                                    ))}
                                </div>
                            )}
                        </div>
                    </div>
                </div>

                {/* Content Section below player */}
                <div className="w-full max-w-7xl mt-12 space-y-12">

                    {/* Metadata & Server Selection */}
                    <div className="grid grid-cols-1 gap-12">
                        <div className="space-y-6">
                            {/* Header Info */}
                            <div className="space-y-4 text-center md:text-left">
                                <div className="flex flex-col md:flex-row md:items-center justify-center md:justify-between gap-4">
                                    <h1 className="text-3xl md:text-5xl font-black tracking-tight leading-tight">{movie.title}</h1>

                                    {/* Mobile Only: Quick Server Access */}
                                    <button
                                        onClick={() => serverSelectionRef.current?.scrollIntoView({ behavior: 'smooth' })}
                                        className="md:hidden flex items-center justify-center gap-2 px-6 py-3 bg-primary text-white rounded-xl font-black uppercase text-xs tracking-widest shadow-lg shadow-red-500/20 active:scale-95 transition-all w-fit mx-auto"
                                    >
                                        <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.5} d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10" />
                                        </svg>
                                        <span>Change Server</span>
                                    </button>
                                </div>
                                <div className="flex flex-wrap items-center justify-center md:justify-start gap-3 sm:gap-4 text-xs sm:text-sm md:text-base text-gray-400 font-medium">
                                    <span className="text-green-500 font-bold">{matchPercentage}% Match</span>
                                    {movie.imdb_rating && movie.imdb_rating > 0 && (
                                        <span className="text-yellow-500 font-semibold">
                                            ⭐ {movie.imdb_rating.toFixed(1)}/10 IMDb
                                        </span>
                                    )}
                                    {(() => {
                                        const localCount = movie.reviews?.length || 0;
                                        const localAvg = movie.average_rating || 0;
                                        const totalCount = localCount + tmdbReviewsCount;

                                        if (totalCount > 0) {
                                            // Calculate combined average

                                            const combinedAvg = ((localAvg * localCount) + (tmdbReviewsAvg * tmdbReviewsCount)) / totalCount;
                                            const percentage = Math.round((combinedAvg / 5) * 100);

                                            return (
                                                <span className="bg-orange-50 px-2 py-1 rounded text-xs text-gray-700">
                                                    {percentage}% Community Score
                                                </span>
                                            );
                                        }
                                        return null;
                                    })()}
                                    <span>{movie.year}</span>
                                    <span className="border border-white/40 px-1.5 rounded text-xs text-white">HD</span>
                                    <span className="capitalize">{movie.content_type}</span>
                                </div>
                            </div>

                            {/* Actions */}
                            <div className="flex items-center justify-center md:justify-start gap-6 pb-6 border-b border-gray-800">
                                <button
                                    onClick={() => addToList(movie.imdb_id)}
                                    className="flex flex-col items-center gap-1 group text-gray-400 hover:text-white transition-colors"
                                >
                                    <div className={`w-8 h-8 flex items-center justify-center border-2 rounded-full transition-colors ${isInList(movie.imdb_id) ? 'border-primary text-primary' : 'border-gray-500 group-hover:border-white'}`}>
                                        <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d={isInList(movie.imdb_id) ? 'M5 13l4 4L19 7' : 'M12 4v16m8-8H4'} />
                                        </svg>
                                    </div>
                                    <span className="text-xs font-bold uppercase tracking-wider">My List</span>
                                </button>

                                <button
                                    onClick={scrollToReviews}
                                    className="flex flex-col items-center gap-1 group text-gray-400 hover:text-white transition-colors"
                                >
                                    <div className={`w-8 h-8 flex items-center justify-center border-2 rounded-full transition-colors ${isFavorite(movie.imdb_id) ? 'border-primary text-primary' : 'border-gray-500 group-hover:border-white'}`}>
                                        <svg className={`w-4 h-4 ${isFavorite(movie.imdb_id) ? 'fill-current' : ''}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4.318 6.318a4.5 4.5 0 000 6.364L12 20.364l7.682-7.682a4.5 4.5 0 00-6.364-6.364L12 7.636l-1.318-1.318a4.5 4.5 0 00-6.364 0z" />
                                        </svg>
                                    </div>
                                    <span className="text-xs font-bold uppercase tracking-wider">Rate</span>
                                </button>

                                {/* Like Button */}
                                <button
                                    onClick={() => handleInteraction('like')}
                                    className="flex flex-col items-center gap-1 group text-gray-400 hover:text-white transition-all active:scale-90"
                                >
                                    <div className={`w-8 h-8 flex items-center justify-center border-2 rounded-full transition-all group-hover:scale-110 ${userInteraction === 'like' ? 'border-primary text-primary bg-primary/10' : 'border-gray-500 group-hover:border-white'}`}>
                                        <svg className="w-4 h-4" viewBox="0 0 24 24" fill={userInteraction === 'like' ? 'currentColor' : 'none'} stroke="currentColor" strokeWidth="2">
                                            <path d="M14 9V5a3 3 0 00-3-3l-4 9v11h11.28a2 2 0 002-1.7l1.38-9a2 2 0 00-2-2.3zM7 22H4a2 2 0 01-2-2v-7a2 2 0 012-2h3" />
                                        </svg>
                                    </div>
                                    <span className="text-[10px] font-bold uppercase tracking-wider">{likesCount} Liked</span>
                                </button>

                                {/* Dislike Button */}
                                <button
                                    onClick={() => handleInteraction('dislike')}
                                    className="flex flex-col items-center gap-1 group text-gray-400 hover:text-white transition-all active:scale-90"
                                >
                                    <div className={`w-8 h-8 flex items-center justify-center border-2 rounded-full transition-all group-hover:scale-110 ${userInteraction === 'dislike' ? 'border-primary text-primary bg-primary/10' : 'border-gray-500 group-hover:border-white'}`}>
                                        <svg className="w-4 h-4" viewBox="0 0 24 24" fill={userInteraction === 'dislike' ? 'currentColor' : 'none'} stroke="currentColor" strokeWidth="2">
                                            <path d="M10 15v4a3 3 0 003 3l4-9V2H5.72a2 2 0 00-2 1.7l-1.38 9a2 2 0 002 2.3zm7-13h3a2 2 0 012 2v7a2 2 0 01-2 2h-3" />
                                        </svg>
                                    </div>
                                    <span className="text-[10px] font-bold uppercase tracking-wider">{dislikesCount} Disliked</span>
                                </button>

                                {/* Share Button */}
                                <ShareButton
                                    movie={movie}
                                    className="flex flex-col items-center gap-1 group text-gray-400 hover:text-white transition-all active:scale-90"
                                    iconSize={16}
                                    showLabel={true}
                                />

                                {/* Watch Party Button */}
                                <button
                                    onClick={handleCreateWatchParty}
                                    className="flex flex-col items-center gap-1 group text-gray-400 hover:text-primary transition-all active:scale-95 ml-auto"
                                >
                                    <div className="w-12 h-12 flex items-center justify-center bg-primary/10 border-2 border-primary/30 rounded-2xl group-hover:border-primary group-hover:bg-primary/20 transition-all shadow-[0_0_15px_rgba(229,9,20,0.1)] group-hover:shadow-[0_0_20px_rgba(229,9,20,0.3)]">
                                        <svg className="w-6 h-6 text-primary group-hover:scale-110 transition-transform" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17 20h5v-2a3 3 0 00-5.356-1.857M17 20H7m10 0v-2c0-.656-.126-1.283-.356-1.857M7 20H2v-2a3 3 0 015.356-1.857M7 20v-2c0-.656.126-1.283.356-1.857m0 0a5.002 5.002 0 019.288 0M15 7a3 3 0 11-6 0 3 3 0 016 0zm6 3a2 2 0 11-4 0 2 2 0 014 0zM7 10a2 2 0 11-4 0 2 2 0 014 0z" />
                                        </svg>
                                    </div>
                                    <span className="text-[10px] font-black uppercase tracking-widest text-primary drop-shadow-sm">Watch Together</span>
                                </button>
                            </div>



                            {/* TV Show: Seasons & Episodes - Moved here for better visibility */}
                            {movie.content_type === 'series' && movie.metadata?.seasons && (
                                <div className="space-y-6 animate-fade-in py-8 border-y border-gray-800/50 mb-6">
                                    <div className="flex items-center justify-between">
                                        <h3 className="text-2xl font-bold text-white flex items-center gap-2">
                                            <span className="text-primary text-3xl">▦</span> Episodes
                                        </h3>

                                        {/* Season Selector */}
                                        <div className="relative">
                                            <select
                                                value={selectedSeason}
                                                onChange={(e) => {
                                                    setSelectedSeason(Number(e.target.value));
                                                    setSelectedEpisode(1); // Reset episode
                                                }}
                                                className="appearance-none bg-dark-800 border border-gray-700 text-white py-2 pl-4 pr-10 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary cursor-pointer font-semibold transition-all hover:bg-dark-700"
                                            >
                                                {movie.metadata?.seasons.map(season => (
                                                    <option key={season.season_number} value={season.season_number}>
                                                        {season.name || `Season ${season.season_number}`}
                                                    </option>
                                                ))}
                                            </select>
                                            <div className="pointer-events-none absolute inset-y-0 right-0 flex items-center px-3 text-gray-400">
                                                <svg className="fill-current h-4 w-4" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20"><path d="M9.293 12.95l.707.707L15.657 8l-1.414-1.414L10 10.828 5.757 6.586 4.343 8z" /></svg>
                                            </div>
                                        </div>
                                    </div>

                                    {/* Enhanced Visibility Episode Selector */}
                                    <div className="mt-8 bg-black/40 rounded-2xl border border-white/5 p-6 backdrop-blur-sm">
                                        <div className="flex items-center justify-between mb-6">
                                            <div className="flex items-center gap-3">
                                                <div className="w-1 h-6 bg-primary rounded-full" />
                                                <h4 className="text-xs font-black uppercase tracking-[0.25em] text-gray-400">Select Episode</h4>
                                            </div>
                                            <div className="text-[10px] font-bold text-gray-600 uppercase tracking-widest">
                                                Season {selectedSeason} • {movie.metadata?.seasons.find(s => s.season_number === selectedSeason)?.episode_count || 0} Episodes
                                            </div>
                                        </div>

                                        <div className="grid grid-cols-6 sm:grid-cols-8 md:grid-cols-10 lg:grid-cols-12 xl:grid-cols-14 gap-2.5">
                                            {Array.from({ length: movie.metadata?.seasons.find(s => s.season_number === selectedSeason)?.episode_count || 0 }).map((_, idx) => {
                                                const episodeNum = idx + 1;
                                                const isSelected = selectedEpisode === episodeNum;

                                                return (
                                                    <button
                                                        key={episodeNum}
                                                        onClick={() => setSelectedEpisode(episodeNum)}
                                                        className={`h-10 w-10 flex items-center justify-center rounded-xl text-sm font-black transition-all duration-300 border ${isSelected
                                                            ? 'bg-primary border-primary text-white shadow-[0_0_25px_rgba(229,9,20,0.4)] z-10 scale-110'
                                                            : 'bg-white/5 border-white/10 text-gray-500 hover:bg-white/10 hover:border-white/30 hover:text-white'
                                                            }`}
                                                    >
                                                        {episodeNum < 10 ? `0${episodeNum}` : episodeNum}
                                                    </button>
                                                );
                                            })}
                                        </div>
                                    </div>
                                </div>
                            )}

                            {/* Synopsis Section */}
                            <div className="space-y-4 animate-fade-in">
                                <h3 className="text-xl font-black uppercase tracking-wider text-primary">Synopsis</h3>
                                <div className="text-base sm:text-lg leading-relaxed text-center md:text-left text-gray-300 max-w-4xl mx-auto md:mx-0 px-2 sm:px-0">
                                    {movie.synopsis || "No synopsis available."}
                                </div>
                            </div>

                            {/* Aggressive Ad Banner 2 */}
                            <div className="py-8 w-full flex justify-center border-y border-white/5 animate-fade-in">
                                <div className="text-center">
                                    <div className="text-[10px] text-dark-400 uppercase tracking-widest mb-2 font-bold">Recommended for you</div>
                                    <AdBanner spot="76dd0e57bb1142a28b4018d6f819315a" width="728" height="90" className="hidden md:flex" />
                                    <AdBanner spot="76dd0e57bb1142a28b4018d6f819315a" width="300" height="250" className="flex md:hidden" />
                                </div>
                            </div>


                            {/* Extended Details */}
                            <div className="grid grid-cols-1 md:grid-cols-2 gap-8 pt-8 border-t border-gray-800">
                                {movieMetadata && (
                                    <>
                                        {/* Left Side: Credits */}
                                        <div className="space-y-4">
                                            {movieMetadata.directors?.length > 0 && (
                                                <div>
                                                    <h4 className="text-gray-500 font-bold uppercase text-xs tracking-widest mb-1">Director</h4>
                                                    <p className="text-white font-medium">{movieMetadata.directors.join(', ')}</p>
                                                </div>
                                            )}
                                            {movieMetadata.writers?.length > 0 && (
                                                <div>
                                                    <h4 className="text-gray-500 font-bold uppercase text-xs tracking-widest mb-1">Writer</h4>
                                                    <p className="text-white font-medium">{movieMetadata.writers.join(', ')}</p>
                                                </div>
                                            )}
                                            {movieMetadata.genres?.length > 0 && (
                                                <div>
                                                    <h4 className="text-gray-500 font-bold uppercase text-xs tracking-widest mb-1">Genres</h4>
                                                    <div className="flex flex-wrap gap-2 mt-1">
                                                        {movieMetadata.genres.map((g: string) => (
                                                            <span key={g} className="text-xs bg-dark-800 px-2 py-1 rounded border border-white/5">{g}</span>
                                                        ))}
                                                    </div>
                                                </div>
                                            )}
                                        </div>

                                        {/* Right Side: Technical Info */}
                                        <div className="space-y-4 text-sm">
                                            {movieMetadata.original_title && (
                                                <div>
                                                    <span className="text-gray-500">Original Title: </span>
                                                    <span className="text-gray-300">{movieMetadata.original_title}</span>
                                                </div>
                                            )}
                                            {movieMetadata.status && (
                                                <div>
                                                    <span className="text-gray-500">Status: </span>
                                                    <span className="text-gray-300">{movieMetadata.status}</span>
                                                </div>
                                            )}
                                            {movieMetadata.original_language && (
                                                <div>
                                                    <span className="text-gray-500">Language: </span>
                                                    <span className="text-gray-300 uppercase">{movieMetadata.original_language}</span>
                                                </div>
                                            )}
                                            {movieMetadata.budget > 0 && (
                                                <div>
                                                    <span className="text-gray-500">Budget: </span>
                                                    <span className="text-gray-300">${(movieMetadata.budget / 1000000).toFixed(1)}M</span>
                                                </div>
                                            )}
                                            {movieMetadata.revenue > 0 && (
                                                <div>
                                                    <span className="text-gray-500">Revenue: </span>
                                                    <span className="text-gray-300">${(movieMetadata.revenue / 1000000).toFixed(1)}M</span>
                                                </div>
                                            )}
                                            {movieMetadata.keywords?.length > 0 && (
                                                <div className="pt-2">
                                                    <h4 className="text-gray-500 font-bold uppercase text-[10px] tracking-widest mb-1">Keywords</h4>
                                                    <div className="flex flex-wrap gap-1">
                                                        {movieMetadata.keywords.slice(0, 10).map((k: string) => (
                                                            <span key={k} className="text-[10px] text-gray-500 italic">#{k.replace(/\s+/g, '')}</span>
                                                        ))}
                                                    </div>
                                                </div>
                                            )}
                                        </div>
                                    </>
                                )}
                            </div>

                            {/* Server Selection - HIDDEN ON DESKTOP RIGHT SIDEBAR VIEW */}
                            <div ref={serverSelectionRef} className="pt-6 scroll-mt-24 xl:hidden">
                                <div className="flex items-center justify-between mb-2 text-center md:text-left">
                                    <h3 className="text-gray-400 font-bold uppercase text-sm tracking-wider">Streaming Servers</h3>
                                    <button onClick={handleRefreshLinks} disabled={refreshing} className="text-xs text-gray-500 hover:text-white uppercase font-bold tracking-wider disabled:opacity-50">
                                        {refreshing ? 'Refreshing...' : 'Refresh'}
                                    </button>
                                </div>
                                <p className="text-[10px] text-gray-500 font-bold italic mb-4 text-center md:text-left">Current server not loading? Try different server from below ↓</p>
                                <div className="flex flex-wrap gap-2 justify-center md:justify-start">
                                    {sortedLinks.map((link, index) => (
                                        <button
                                            key={link.id}
                                            onClick={() => handleServerSelect(link)}
                                            className={`px-4 py-2 rounded-md text-sm font-bold transition-all flex items-center gap-2 ${selectedLink?.id === link.id
                                                ? 'bg-white text-black shadow-lg scale-105'
                                                : 'bg-dark-800 text-gray-300 hover:bg-dark-700'
                                                }`}
                                        >
                                            <span className={selectedLink?.id === link.id ? 'text-black' : 'text-gray-400'}>{index + 1}.</span>
                                            {link.server_name}

                                            {(link.server_name === 'VidSrc ME' || link.server_name === 'MultiEmbed HD' || link.server_name === 'VidSrc CC') && (
                                                <span className="bg-yellow-400 text-black text-[10px] font-black px-1.5 py-0.5 rounded leading-none italic">FAST</span>
                                            )}
                                            {link.server_name?.toLowerCase().includes('autoembed') && (
                                                <span className="bg-green-500 text-white text-[10px] font-black px-1.5 py-0.5 rounded leading-none italic uppercase">AD FREE</span>
                                            )}
                                            {link.server_name === 'VidSrc VIP' && (
                                                <span className="bg-green-500 text-black text-[10px] font-black px-1.5 py-0.5 rounded leading-none italic">DOWNLOAD</span>
                                            )}

                                            {link.quality && <span className="ml-1 text-[10px] opacity-75 font-normal">HD</span>}
                                        </button>
                                    ))}
                                </div>
                            </div>
                        </div>
                    </div>


                    {/* Cast Section */}
                    <div className="mt-12">
                        {imdbId && <CastSection cast={cast} loading={loadingCast} />}
                    </div>


                    {/* Review Section */}
                    {movie && (
                        <div ref={reviewSectionRef}>
                            <ReviewSection
                                imdbId={movie.imdb_id}
                                onReviewAdded={() => { loadMovie(); }}
                            />
                        </div>
                    )}

                    {/* Recommended for You - Full Width Carousel */}
                    <div className="w-full mt-12 mb-12 bg-black/20">
                        <MovieCarousel title="Recommended for You" movies={relatedMovies} />
                    </div>
                </div>
            </div>
            <SocialBar />
        </div>
    );
};
