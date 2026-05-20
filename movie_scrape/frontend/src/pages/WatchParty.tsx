import React, { useState, useEffect, useRef } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import Hls from 'hls.js';
import { apiService } from '../services/api.service';
import { useAuth } from '../context/AuthContext';
import { LoadingSpinner } from '../components/LoadingSpinner';
import type { Room, ChatMessage as GlobalChatMessage } from '../types';

interface ChatMessage extends GlobalChatMessage {
    msg_type?: 'user' | 'progress';
    time?: number;
}

export const WatchParty: React.FC = () => {
    const { code } = useParams<{ code: string }>();
    const navigate = useNavigate();
    const { user } = useAuth();

    const videoRef = useRef<HTMLVideoElement>(null);
    const iframeRef = useRef<HTMLIFrameElement>(null);
    const hlsRef = useRef<Hls | null>(null);
    const wsRef = useRef<WebSocket | null>(null);
    const scrollRef = useRef<HTMLDivElement>(null);

    const [room, setRoom] = useState<Room | null>(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [messages, setMessages] = useState<ChatMessage[]>([]);
    const [newMessage, setNewMessage] = useState('');
    const [selectedSeason, setSelectedSeason] = useState(1);
    const [selectedEpisode, setSelectedEpisode] = useState(1);
    const reconnectTimeoutRef = useRef<number | null>(null);
    const isInternalRef = useRef(false);
    const lastUrlRef = useRef<string | null>(null);
    const estimatedTimeRef = useRef(0);
    const [syncKey, setSyncKey] = useState(0);
    const [iframeUrl, setIframeUrl] = useState<string>('');
    const roomRef = useRef<Room | null>(null);
    const seasonRef = useRef(1);
    const episodeRef = useRef(1);
    const leaderTimeRef = useRef(0);
    const [members, setMembers] = useState<string[]>([]);
    const [reactions, setReactions] = useState<{ id: number, emoji: string, user: string }[]>([]);
    const [roomStatus, setRoomStatus] = useState<string>('');
    const [sidebarTab, setSidebarTab] = useState<'chat' | 'members'>('chat');
    const [currentPoll, setCurrentPoll] = useState<any>(null);
    const [pingNotify, setPingNotify] = useState<{ from: string, time?: number } | null>(null);
    const [showPollCreator, setShowPollCreator] = useState(false);
    const [isFullscreen, setIsFullscreen] = useState(false);
    const [showFsChat, setShowFsChat] = useState(true);
    const [unreadCount, setUnreadCount] = useState(0);
    const [fsChatPos, setFsChatPos] = useState({ x: 0, y: 0 }); // Offset from bottom-right (8, 8)
    const [isDragging, setIsDragging] = useState(false);
    const playerContainerRef = useRef<HTMLDivElement>(null);
    const fsScrollRef = useRef<HTMLDivElement>(null);

    useEffect(() => { roomRef.current = room; }, [room]);
    useEffect(() => { seasonRef.current = selectedSeason; }, [selectedSeason]);
    useEffect(() => { episodeRef.current = selectedEpisode; }, [selectedEpisode]);

    useEffect(() => {
        if (code) {
            loadRoom();
        }
    }, [code]);

    useEffect(() => {
        if (room && !wsRef.current) {
            connectWebSocket();
        }
        return () => {
            if (wsRef.current) {
                wsRef.current.close();
                wsRef.current = null;
            }
            if (reconnectTimeoutRef.current) {
                window.clearTimeout(reconnectTimeoutRef.current);
            }
        };
    }, [room?.code]);

    useEffect(() => {
        if (scrollRef.current) {
            scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
        }
        if (fsScrollRef.current) {
            fsScrollRef.current.scrollTop = fsScrollRef.current.scrollHeight;
        }
        // Increment unread count if fullscreen chat is hidden
        if (isFullscreen && !showFsChat && messages.length > 0) {
            setUnreadCount(prev => prev + 1);
        }
    }, [messages]);

    // Reset unread count when opening chat
    useEffect(() => {
        if (showFsChat) setUnreadCount(0);
    }, [showFsChat]);

    // Detect Fullscreen changes (Intercept native player fullscreen too)
    // Detect Fullscreen changes and Handle Draggable Icon
    useEffect(() => {
        const handleFsChange = () => {
            const fsElement = document.fullscreenElement;
            setIsFullscreen(!!fsElement);

            // If an iframe or sub-player went FS, try to "take over" FS with our container 
            // so our chat/controls are visible on top.
            if (fsElement && fsElement !== playerContainerRef.current) {
                playerContainerRef.current?.requestFullscreen({ navigationUI: 'hide' })
                    .catch(() => {
                        // If it fails, the social-first UI strategy ensures we still have custom FS buttons
                    });
            }
        };

        const handleDrag = (e: MouseEvent) => {
            if (!isDragging) return;
            // Negative movement because x/y state is "offset from right/bottom"
            setFsChatPos(prev => ({
                x: prev.x - e.movementX,
                y: prev.y - e.movementY
            }));
        };

        const stopDrag = () => setIsDragging(false);

        document.addEventListener('fullscreenchange', handleFsChange);
        window.addEventListener('mousemove', handleDrag);
        window.addEventListener('mouseup', stopDrag);

        return () => {
            document.removeEventListener('fullscreenchange', handleFsChange);
            window.removeEventListener('mousemove', handleDrag);
            window.removeEventListener('mouseup', stopDrag);
        };
    }, [isDragging]);

    const toggleFullscreen = () => {
        if (!document.fullscreenElement) {
            playerContainerRef.current?.requestFullscreen().catch(err => {
                console.error(`Error attempting to enable fullscreen: ${err.message}`);
            });
        } else {
            document.exitFullscreen();
        }
    };

    // Shadow timer for progress estimation - DELTA BASED for high accuracy
    useEffect(() => {
        if (!room?.is_playing) return;

        let lastTick = performance.now();
        const interval = setInterval(() => {
            const now = performance.now();
            const delta = (now - lastTick) / 1000;
            lastTick = now;
            estimatedTimeRef.current += delta;
        }, 1000);

        return () => clearInterval(interval);
    }, [room?.is_playing]);

    // Leader Heartbeat - Keeps room state alive in DB
    useEffect(() => {
        if (!room || !user || !room.host_email || !user.email) return;

        const isHost = user.email.toLowerCase() === room.host_email.toLowerCase();
        if (!isHost) return;

        console.log("💓 Heartbeat started as Leader:", user.email);

        const heartbeatInterval = setInterval(() => {
            if (wsRef.current?.readyState === WebSocket.OPEN) {
                const video = videoRef.current;
                const currentTime = video ? video.currentTime : estimatedTimeRef.current;

                wsRef.current.send(JSON.stringify({
                    action: 'heartbeat',
                    time: currentTime
                }));
            }
        }, 3000);

        return () => clearInterval(heartbeatInterval);
    }, [room?.code, room?.host_email, user?.email]);

    const loadRoom = async () => {
        try {
            setLoading(true);
            setError(null);
            console.log(`🔍 Attempting to load room with code: [${code}]`);
            const data = await apiService.getRoom(code!.trim());
            console.log("✅ Room loaded successfully:", data.code);
            setRoom(data);
            roomRef.current = data; // Sync ref immediately
            setMessages(data.messages || []);

            const s = data.current_season || 1;
            const e = data.current_episode || 1;

            if (data.movie_details.content_type === 'series') {
                setSelectedSeason(s);
                seasonRef.current = s;
                setSelectedEpisode(e);
                episodeRef.current = e;
            }

            const links = data?.movie_details?.links || [];

            // Find correct initial link
            const initialLink = links.find((l: any) =>
                l?.is_active &&
                l?.stream_url &&
                (data?.movie_details?.content_type !== 'series' || (l.season === s && l.episode === e))
            ) || links.find((l: any) => l?.is_active && l?.stream_url);

            if (initialLink) {
                const baseUrl = apiService.getProxyUrl(data.movie, initialLink.link_id || initialLink.id);
                const params = new URLSearchParams();
                if (data.movie_details.content_type === 'series') {
                    params.append('s', s.toString());
                    params.append('e', e.toString());
                }
                const proxyUrl = `${baseUrl}${params.toString() ? '?' + params.toString() : ''}`;
                setIframeUrl(proxyUrl);
            }

            // INITIALIZE SYNC TIMER - CRITICAL FIX
            if (data.current_time) {
                console.log(`⏱️ Initializing estimated time to: ${data.current_time}s`);
                estimatedTimeRef.current = data.current_time;
            }
        } catch (err: any) {
            console.error("❌ Error loading room:", err);
            const message = err.message || "";
            if (message.includes('404') || message.toLowerCase().includes('not found')) {
                setError(`Room "${code}" not found. Please check the code and try again.`);
            } else if (message.includes('401') || message.includes('403')) {
                setError("You don't have permission to join this room. Please login first.");
            } else {
                setError("Room not found or you don't have permission to join.");
            }
        } finally {
            setLoading(false);
        }
    };


    const connectWebSocket = () => {
        // PREVENT DOUBLE CONNECTIONS - CRITICAL FIX
        if (wsRef.current) {
            if (wsRef.current.readyState === WebSocket.OPEN || wsRef.current.readyState === WebSocket.CONNECTING) {
                console.log("⚠️ WebSocket already connecting or open, skipping...");
                return;
            }
        }

        // Get backend URL from environment or use current host for local dev
        const backendUrl = import.meta.env.VITE_API_BASE_URL || window.location.origin;
        const wsProtocol = backendUrl.startsWith('https') ? 'wss' : 'ws';
        const wsHost = backendUrl.replace(/^https?:\/\//, '').replace(/\/.*$/, '');

        const token = localStorage.getItem('access_token');
        const wsUrl = `${wsProtocol}://${wsHost}/ws/watch-party/${code}/${token ? `?token=${token}` : ''}`;

        console.log("🔌 Connecting to WebSocket:", wsUrl.split('?')[0] + "...(token hidden)");

        const ws = new WebSocket(wsUrl);
        wsRef.current = ws;

        ws.onopen = () => {
            console.log("✅ WebSocket connected");
            // setWsStatus('open');
        };

        ws.onmessage = (event) => {
            const data = JSON.parse(event.data);
            handleWebSocketMessage(data);
        };

        ws.onerror = (error) => {
            console.error("❌ WebSocket error:", error);
            // setWsStatus('error');
        };

        ws.onclose = (e) => {
            console.log(`🔌 WebSocket disconnected (code: ${e.code}, reason: ${e.reason})`);
            // setWsStatus('closed');
            wsRef.current = null;

            // Auto-reconnect after 3 seconds
            reconnectTimeoutRef.current = window.setTimeout(() => {
                if (!wsRef.current) {
                    connectWebSocket();
                }
            }, 3000);
        };
    };

    const handleWebSocketMessage = (data: any) => {
        const video = videoRef.current;
        console.log("📥 WS Message Received:", data.action, data.time || "");

        if (data.action === 'play') {
            if (video) {
                isInternalRef.current = true;
                const drift = Math.abs(video.currentTime - data.time);
                if (drift > 1.5) {
                    video.currentTime = data.time;
                }
                video.play().finally(() => {
                    setTimeout(() => { isInternalRef.current = false; }, 500);
                });
            }
        } else if (data.action === 'pause') {
            if (video) {
                isInternalRef.current = true;
                video.pause();
                const drift = Math.abs(video.currentTime - data.time);
                if (drift > 0.5) {
                    video.currentTime = data.time;
                }
                setTimeout(() => { isInternalRef.current = false; }, 500);
            }
        } else if (data.action === 'seek') {
            if (video) {
                const drift = Math.abs(video.currentTime - data.time);
                if (drift > 1.0) {
                    isInternalRef.current = true;
                    video.currentTime = data.time;
                    setTimeout(() => { isInternalRef.current = false; }, 500);
                }
            }
        } else if (data.action === 'presence') {
            setMembers(data.members || []);
            const sysMsg: ChatMessage = {
                id: Date.now(),
                message: `${data.user.split('@')[0]} has ${data.event === 'join' ? 'joined' : 'left'} the party!`,
                user_email: 'System',
                timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
            };
            setMessages(prev => [...prev, sysMsg]);
        } else if (data.action === 'reaction') {
            const id = Date.now() + Math.random();
            setReactions(prev => [...prev.slice(-10), { id, emoji: data.emoji, user: data.user }]);
            setTimeout(() => {
                setReactions(prev => prev.filter(r => r.id !== id));
            }, 3000);
        } else if (data.action === 'status_update') {
            setRoomStatus(data.status);
        } else if (data.action === 'chat_message') {
            console.log("💬 Chat message received:", data);
            const msg: ChatMessage = {
                id: Date.now() + Math.random(), // More unique ID
                user_email: data.user,
                message: data.message,
                msg_type: data.msg_type || 'user',
                time: data.time, // Include precision time
                timestamp: data.timestamp || new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
            };
            setMessages(prev => [...prev, msg]);
        } else if (data.action === 'content_change') {
            setSelectedSeason(data.season);
            setSelectedEpisode(data.episode);
            seasonRef.current = data.season;
            episodeRef.current = data.episode;

            if (roomRef.current?.movie_details?.links) {
                const links = roomRef.current.movie_details.links;
                const newLink = links.find((l: any) =>
                    l.is_active && l.season === data.season && l.episode === data.episode
                ) || links.find((l: any) => l.is_active && l.stream_url);

                if (newLink) {
                    const baseUrl = apiService.getProxyUrl(roomRef.current.movie, newLink.link_id || newLink.id);
                    const params = new URLSearchParams();
                    params.append('s', data.season.toString());
                    params.append('e', data.episode.toString());
                    const proxyUrl = `${baseUrl}?${params.toString()}`;

                    setIframeUrl(proxyUrl);
                    setSyncKey(prev => prev + 1);
                }
            }
        } else if (data.action === 'heartbeat') {
            const leaderTime = data.time;
            leaderTimeRef.current = leaderTime;
            const currentDrift = Math.abs(estimatedTimeRef.current - leaderTime);

            if (video) {
                if (currentDrift > 10) {
                    isInternalRef.current = true;
                    video.currentTime = leaderTime;
                    setTimeout(() => { isInternalRef.current = false; }, 500);
                }
            } else if (iframeRef.current) {
                estimatedTimeRef.current = leaderTime;
            }
        } else if (data.action === 'poll_update') {
            setCurrentPoll(data.poll);
        } else if (data.action === 'ping') {
            if (data.target.toLowerCase() === user?.email.toLowerCase()) {
                setPingNotify({ from: data.from, time: data.time });
                setTimeout(() => setPingNotify(null), 10000); // Hide after 10s
            }
        }

        // Update local room state for sync labels
        setRoom(prev => {
            if (!prev) return prev;
            const updated = { ...prev };
            if (data.action === 'play') updated.is_playing = true;
            if (data.action === 'pause') updated.is_playing = false;
            if (['play', 'pause', 'seek', 'heartbeat'].includes(data.action)) {
                updated.current_time = data.time;
                // SYNC SHADOW TIMER - CRITICAL FIX for shared progress accuracy
                estimatedTimeRef.current = data.time;
            }
            if (data.action === 'content_change') {
                updated.current_season = data.season;
                updated.current_episode = data.episode;
            }
            roomRef.current = updated;
            return updated;
        });
    };

    const sendWSMessage = (data: any) => {
        if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
            wsRef.current.send(JSON.stringify(data));
        }
    };

    const handlePlay = () => {
        if (isInternalRef.current) return;
        const time = videoRef.current ? videoRef.current.currentTime : estimatedTimeRef.current;
        sendWSMessage({ action: 'play', time });
    };

    const handlePause = () => {
        if (isInternalRef.current) return;
        const time = videoRef.current ? videoRef.current.currentTime : estimatedTimeRef.current;
        sendWSMessage({ action: 'pause', time });
    };

    const handleSeek = () => {
        if (isInternalRef.current) return;
        const time = videoRef.current ? videoRef.current.currentTime : estimatedTimeRef.current;
        sendWSMessage({ action: 'seek', time });
    };

    const handleSendMessage = (e: React.FormEvent) => {
        e.preventDefault();
        if (!newMessage.trim()) return;
        sendWSMessage({ action: 'chat_message', message: newMessage });
        setNewMessage('');
    };

    const handleContentChange = (season: number, episode: number) => {
        setSelectedSeason(season);
        setSelectedEpisode(episode);
        seasonRef.current = season;
        episodeRef.current = episode;

        if (roomRef.current?.movie_details?.links) {
            const links = roomRef.current.movie_details.links;
            const newLink = links.find((l: any) =>
                l.is_active && l.season === season && l.episode === episode
            ) || links.find((l: any) => l.is_active && l.stream_url);

            if (newLink) {
                const baseUrl = apiService.getProxyUrl(roomRef.current.movie, newLink.link_id || newLink.id);
                const params = new URLSearchParams();
                params.append('s', season.toString());
                params.append('e', episode.toString());
                const proxyUrl = `${baseUrl}?${params.toString()}`;

                setIframeUrl(proxyUrl);
                setSyncKey(prev => prev + 1);
            }
        }
        sendWSMessage({ action: 'content_change', season, episode });
    };

    const handleShareProgress = () => {
        const time = (videoRef.current && isNativePlayer) ? videoRef.current.currentTime : estimatedTimeRef.current;

        const hours = Math.floor(time / 3600);
        const mins = Math.floor((time % 3600) / 60);
        const secs = Math.floor(time % 60);

        let timeStr = "";
        if (hours > 0) {
            timeStr = `${hours}:${mins < 10 ? '0' : ''}${mins}:${secs < 10 ? '0' : ''}${secs}`;
        } else {
            timeStr = `${mins}:${secs < 10 ? '0' : ''}${secs}`;
        }

        let message = `Watching at ${timeStr}`;
        if (room?.movie_details?.content_type === 'series') {
            message = `Watching S${selectedSeason}E${selectedEpisode} @ ${timeStr}`;
        }

        sendWSMessage({ action: 'chat_message', message, msg_type: 'progress', time });
    };

    const handlePingUser = (targetEmail: string) => {
        const currentTime = videoRef.current ? videoRef.current.currentTime : estimatedTimeRef.current;
        sendWSMessage({ action: 'ping_user', target: targetEmail, time: currentTime });
    };

    const handleCreatePoll = (question: string, options: string[]) => {
        sendWSMessage({ action: 'poll_create', question, options });
        setShowPollCreator(false);
    };

    const handleVotePoll = (option: string) => {
        sendWSMessage({ action: 'poll_vote', option });
    };

    const handleManualSync = () => {
        const input = prompt("Enter your current time (e.g. 1:22:15 or 52:30):");
        if (!input) return;

        try {
            const parts = input.split(':').map(Number);
            let totalSeconds = 0;
            if (parts.length === 3) {
                totalSeconds = (parts[0] || 0) * 3600 + (parts[1] || 0) * 60 + (parts[2] || 0);
            } else if (parts.length === 2) {
                totalSeconds = (parts[0] || 0) * 60 + (parts[1] || 0);
            } else {
                totalSeconds = Number(input);
            }

            if (isNaN(totalSeconds)) throw new Error("Invalid format");

            estimatedTimeRef.current = totalSeconds;
            if (videoRef.current) videoRef.current.currentTime = totalSeconds;

            // Broadcast the correction if host
            if (isHost) {
                sendWSMessage({ action: 'seek', time: totalSeconds });
            }
        } catch (e) {
            alert("Invalid format! Use MM:SS or HH:MM:SS");
        }
    };

    // Video mounting logic (simplified from Watch.tsx)
    useEffect(() => {
        if (room) {
            const movie = room.movie_details;
            if (!movie || !movie.links) return;

            // Find appropriate link based on season/episode if series
            let activeLink;
            if (movie.content_type === 'series') {
                activeLink = movie.links.find((l: any) =>
                    l.is_active &&
                    l.stream_url &&
                    l.season === selectedSeason &&
                    l.episode === selectedEpisode
                );
                // Fallback to any link if specific episode not found
                if (!activeLink) {
                    activeLink = movie.links.find((l: any) => l.is_active && l.stream_url);
                }
            } else {
                activeLink = movie.links.find((l: any) => l.is_active && l.stream_url);
            }

            if (activeLink) {
                const url = activeLink.stream_url;

                // PREVENT REDUNDANT RELOADS - CRITICAL FIX
                if (lastUrlRef.current === url) return;
                lastUrlRef.current = url;

                const isHls = url.toLowerCase().endsWith('.m3u8');
                const isDirect = url.toLowerCase().match(/\.(mp4|webm|ogg)$/);

                if (isHls || isDirect) {
                    if (videoRef.current) {
                        // Cleanup old HLS
                        if (hlsRef.current) {
                            hlsRef.current.destroy();
                            hlsRef.current = null;
                        }

                        if (isHls) {
                            if (Hls.isSupported()) {
                                const hls = new Hls();
                                hls.loadSource(url);
                                hls.attachMedia(videoRef.current);
                                hlsRef.current = hls;
                            } else if (videoRef.current.canPlayType('application/vnd.apple.mpegurl')) {
                                videoRef.current.src = url;
                            }
                        } else {
                            videoRef.current.src = url;
                        }
                    }
                } else {
                    // Use proxy if available, otherwise raw stream_url
                    const finalUrl = activeLink.proxy_url || url;
                    setIframeUrl(finalUrl);
                }
            }
        }
    }, [room?.code, selectedSeason, selectedEpisode]); // Use room.code instead of whole room


    // Initial state sync from room
    useEffect(() => {
        if (room) {
            if (videoRef.current) {
                const video = videoRef.current;
                if (room.current_time > 0) {
                    video.currentTime = room.current_time;
                }
                if (room.is_playing) {
                    video.play().catch(e => console.log("Initial autoplay prevented", e));
                }
            } else {
                // For iframes, ensure shadow timer is synced
                if (room.current_time > 0) {
                    estimatedTimeRef.current = room.current_time;
                }
            }
        }
    }, [room?.code]);

    // Removed keyboard shortcuts useEffect

    const movie = room?.movie_details;
    const activeLinks = movie?.links || [];
    const isHost = user?.email?.toLowerCase() === room?.host_email?.toLowerCase();
    const isNativePlayer = activeLinks.some((l: any) =>
        l?.is_active &&
        l?.stream_url &&
        (l.stream_url.toLowerCase().endsWith('.m3u8') || l.stream_url.toLowerCase().match(/\.(mp4|webm|ogg)$/))
    );

    return (
        <div className="min-h-screen bg-dark-900 text-white flex flex-col md:flex-row pt-20">
            {/* Player Section */}
            <div className="flex-1 bg-black flex flex-col items-center justify-center relative p-4">
                {/* Fallback Guards inside the layout to prevent total black screen */}
                {(loading && !room) && (
                    <div className="absolute inset-0 z-50 bg-black flex flex-col items-center justify-center">
                        <LoadingSpinner size="lg" />
                        <p className="mt-4 text-gray-500 uppercase tracking-widest text-[10px]">Connecting to Party...</p>
                    </div>
                )}
                {error && (
                    <div className="absolute inset-0 z-50 bg-black/90 flex flex-col items-center justify-center p-10 text-center">
                        <div className="text-red-500 text-4xl mb-4">⚠️</div>
                        <p className="max-w-md">{error || "An unexpected error occurred."}</p>
                        <button onClick={loadRoom} className="mt-6 px-6 py-2 bg-primary rounded-full text-xs font-bold uppercase hover:scale-105 transition">Retry Connection</button>
                    </div>
                )}

                <button
                    onClick={() => navigate(-1)}
                    className="absolute top-4 left-4 z-10 bg-dark-800/80 p-2 rounded-full hover:bg-dark-700 transition"
                >
                    <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 19l-7-7 7-7" />
                    </svg>
                </button>

                <div ref={playerContainerRef} className="w-full max-w-5xl aspect-video bg-dark-800 rounded-xl overflow-hidden shadow-2xl relative group">
                    {!room ? (
                        <div className="w-full h-full flex flex-col items-center justify-center">
                            <LoadingSpinner size="md" />
                            <p className="mt-4 text-gray-400 text-[10px] uppercase font-bold">Waiting for room data...</p>
                        </div>
                    ) : isNativePlayer ? (
                        <video
                            ref={videoRef}
                            className="w-full h-full"
                            controls
                            controlsList="nofullscreen"
                            onContextMenu={(e) => e.preventDefault()}
                            onPlay={handlePlay}
                            onPause={handlePause}
                            onSeeked={handleSeek}
                        />
                    ) : (
                        <div className="w-full h-full relative">
                            <iframe
                                key={`iframe-${syncKey}`}
                                ref={iframeRef}
                                src={iframeUrl || (activeLinks.find((l: any) => l.is_active)?.stream_url)}
                                className="w-full h-full border-0"
                                allow="autoplay; encrypted-media"
                            />

                            {/* BLOCK NATIVE FULLSCREEN BUTTON CLICKS (Bottom-Right Corner) */}
                            <div
                                className="absolute bottom-0 right-0 w-12 h-12 z-[25] cursor-default"
                                title="Use the Social Fullscreen button to chat!"
                            />

                            {/* FLOATING REACTIONS LAYER */}
                            <div className="absolute inset-0 pointer-events-none overflow-hidden z-20">
                                {reactions.map(r => (
                                    <div
                                        key={r.id}
                                        className="absolute bottom-10 animate-float-up opacity-0 flex flex-col items-center"
                                        style={{ left: `${20 + (Math.random() * 60)}%` }}
                                    >
                                        <span className="text-4xl filter drop-shadow-lg">{r.emoji}</span>
                                        <span className="text-[8px] font-bold text-white bg-black/50 px-1 rounded whitespace-nowrap">{r.user.split('@')[0]}</span>
                                    </div>
                                ))}
                            </div>
                        </div>
                    )}

                    {/* SOCIAL OVERLAYS (PING & POLL) */}
                    <div className="absolute inset-0 pointer-events-none z-30 flex flex-col items-center justify-center p-4">
                        {/* PING NOTIFICATION */}
                        {pingNotify && (
                            <div className="pointer-events-auto bg-black/90 backdrop-blur-xl border-2 border-primary/50 p-5 rounded-3xl animate-bounce shadow-[0_0_50px_rgba(229,9,20,0.5)] flex flex-col items-center gap-4 max-w-xs text-center border-t-primary border-b-primary">
                                <div className="text-primary animate-pulse bg-primary/10 p-3 rounded-2xl">
                                    <svg className="w-8 h-8" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.5} d="M15 17h5l-1.405-1.405A2.032 2.032 0 0118 14.158V11a6.002 6.002 0 00-4-5.659V5a2 2 0 10-4 0v.341C7.67 6.165 6 8.388 6 11v3.159c0 .538-.214 1.055-.595 1.436L4 17h5m6 0v1a3 3 0 11-6 0v-1m6 0H9" />
                                    </svg>
                                </div>
                                <div>
                                    <p className="text-[10px] font-black uppercase tracking-[0.2em] text-primary mb-1">Incoming Sync Ping</p>
                                    <p className="font-bold text-sm text-white">
                                        {pingNotify.from.split('@')[0]} wants you to sync up!
                                    </p>
                                </div>
                                <div className="grid grid-cols-2 gap-2 w-full">
                                    <button
                                        onClick={() => {
                                            handleShareProgress();
                                            setPingNotify(null);
                                        }}
                                        className="bg-white/10 hover:bg-white/20 text-white text-[9px] font-black py-2.5 px-3 rounded-xl transition-all uppercase tracking-tighter border border-white/10"
                                    >
                                        Share Mine
                                    </button>
                                    {pingNotify.time !== undefined && (
                                        <button
                                            onClick={() => {
                                                if (videoRef.current) videoRef.current.currentTime = pingNotify.time!;
                                                estimatedTimeRef.current = pingNotify.time!;
                                                setPingNotify(null);
                                            }}
                                            className="bg-primary hover:bg-red-700 text-white text-[9px] font-black py-2.5 px-3 rounded-xl transition-all uppercase tracking-tighter shadow-lg shadow-primary/20"
                                        >
                                            Jump to Theirs
                                        </button>
                                    )}
                                </div>
                            </div>
                        )}

                        {/* POLL DISPLAY */}
                        {currentPoll && (
                            <div className="pointer-events-auto mt-4 bg-dark-900/90 backdrop-blur-md border border-white/10 p-6 rounded-2xl shadow-2xl w-full max-w-sm">
                                <h3 className="text-sm font-black uppercase tracking-widest mb-4 flex items-center gap-2">
                                    <span className="w-2 h-2 bg-primary rounded-full animate-ping" />
                                    Live Poll: {currentPoll.question}
                                </h3>
                                <div className="space-y-3">
                                    {Object.entries(currentPoll.options).map(([option, voters]: [string, any]) => {
                                        const totalVotes = Object.values(currentPoll.options).reduce((a: any, b: any) => a + b.length, 0) as number;
                                        const percent = totalVotes === 0 ? 0 : Math.round((voters.length / totalVotes) * 100);
                                        const hasVoted = voters.includes(user?.email);

                                        return (
                                            <button
                                                key={option}
                                                onClick={() => handleVotePoll(option)}
                                                className={`w-full group relative h-10 rounded-xl overflow-hidden border transition-all ${hasVoted ? 'border-primary' : 'border-white/5 hover:border-white/20'}`}
                                            >
                                                <div
                                                    className={`absolute inset-y-0 left-0 transition-all duration-500 ${hasVoted ? 'bg-primary/20' : 'bg-white/5'}`}
                                                    style={{ width: `${percent}%` }}
                                                />
                                                <div className="absolute inset-0 px-4 flex items-center justify-between text-xs font-bold">
                                                    <span>{option}</span>
                                                    <span className="opacity-60">{percent}%</span>
                                                </div>
                                            </button>
                                        );
                                    })}
                                </div>
                                <p className="text-[9px] text-center text-gray-500 font-bold uppercase mt-4 tracking-widest">
                                    {String(Object.values(currentPoll.options).reduce((a: any, b: any) => a + (b?.length || 0), 0))} Total Votes
                                </p>
                            </div>
                        )}
                    </div>

                    <div className="absolute top-4 right-4 flex gap-2">
                        <div
                            onClick={() => {
                                if (code) {
                                    navigator.clipboard.writeText(code);
                                    alert("Room Code Copied: " + code);
                                }
                            }}
                            className="bg-primary px-3 py-1 rounded-full text-[10px] font-black tracking-widest animate-pulse flex items-center gap-2 cursor-pointer hover:scale-105 transition-transform"
                            title="Click to copy code"
                        >
                            <svg className="w-3 h-3 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 5H6a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2v-1M8 5a2 2 0 002 2h2a2 2 0 002-2M8 5a2 2 0 012-2h2a2 2 0 012 2m0 0h2a2 2 0 012 2v3m2 4H10m0 0l3-3m-3 3l3 3" />
                            </svg>
                            CODE: {code}
                        </div>
                        <button
                            onClick={toggleFullscreen}
                            className="bg-dark-800/80 p-2 rounded-full hover:bg-primary/20 hover:text-primary transition-all cursor-pointer group"
                            title={isFullscreen ? "Exit Fullscreen" : "Enter Fullscreen"}
                        >
                            {isFullscreen ? (
                                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 9L4 4m0 0l0 5m0-5l5 0m6 0l5 5m0-5l-5 0m5 0l0 5m-11 6l-5 5m0-5l0 5m0-5l5 0m6 0l5-5m0 5l-5 0m5 0l0-5" />
                                </svg>
                            ) : (
                                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 8V4m0 0h4M4 4l5 5m11-1V4m0 0h-4m4 0l-5 5M4 16v4m0 0h4m-4 0l5-5m11 5l-5-5m5 5v-4m0 4h-4" />
                                </svg>
                            )}
                        </button>
                    </div>

                    {/* FULLSCREEN CHAT OVERLAY (YouTube Style) */}
                    {isFullscreen && (
                        <div className="absolute inset-x-0 bottom-0 top-0 pointer-events-none z-[100] flex justify-end p-4">
                            <div className={`pointer-events-auto h-full flex flex-col transition-all duration-500 ease-in-out ${showFsChat ? 'w-80 translate-x-0' : 'w-0 translate-x-20 opacity-0 pointer-events-none'}`}>
                                <div className="flex-1 bg-black/60 backdrop-blur-md border border-white/10 rounded-2xl flex flex-col overflow-hidden shadow-2xl">
                                    <div className="p-3 border-b border-white/10 flex items-center justify-between bg-white/5">
                                        <div className="flex items-center gap-2">
                                            <div className="w-1.5 h-1.5 bg-primary rounded-full animate-pulse" />
                                            <span className="text-[10px] font-black uppercase tracking-widest text-primary">Live Party Chat</span>
                                        </div>
                                        <button onClick={() => setShowFsChat(false)} className="text-gray-400 hover:text-white transition-colors">
                                            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                                            </svg>
                                        </button>
                                    </div>
                                    <div ref={fsScrollRef} className="flex-1 overflow-y-auto p-4 space-y-3 scrollbar-hide">
                                        {messages.map((msg) => {
                                            const isMe = msg.user_email.toLowerCase() === user?.email?.toLowerCase();
                                            const isProgress = msg.msg_type === 'progress';

                                            return (
                                                <div key={msg.id} className="flex flex-col">
                                                    <div className="flex items-center gap-2 mb-0.5">
                                                        <span className={`text-[8px] font-black uppercase ${isMe ? 'text-primary' : 'text-gray-400'}`}>
                                                            {isMe ? 'You' : msg.user_email.split('@')[0]}
                                                        </span>
                                                        <span className="text-[7px] text-gray-500 italic">{msg.timestamp}</span>
                                                    </div>
                                                    <p className={`text-[11px] leading-snug font-bold p-2 rounded-lg border ${isProgress
                                                        ? 'bg-primary/20 border-primary/30 text-primary'
                                                        : 'bg-white/5 border-white/10 text-gray-100'}`}>
                                                        {msg.message}
                                                    </p>
                                                </div>
                                            );
                                        })}
                                    </div>
                                    <div className="p-3 bg-white/5 border-t border-white/10">
                                        <form onSubmit={handleSendMessage} className="relative">
                                            <input
                                                type="text"
                                                value={newMessage}
                                                onChange={(e) => setNewMessage(e.target.value)}
                                                placeholder="Chat in fullscreen..."
                                                className="w-full bg-black/40 border border-white/10 rounded-xl px-3 py-2 text-[11px] focus:border-primary focus:ring-1 focus:ring-primary outline-none transition-all pr-10"
                                            />
                                            <button type="submit" className="absolute right-2 top-1/2 -translate-y-1/2 text-primary hover:scale-110 transition-transform">
                                                <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 20 20">
                                                    <path d="M10.894 2.553a1 1 0 00-1.788 0l-7 14a1 1 0 001.169 1.409l5-1.429A1 1 0 009 15.571V11a1 1 0 112 0v4.571a1 1 0 00.725.962l5 1.428a1 1 0 001.17-1.408l-7-14z" />
                                                </svg>
                                            </button>
                                        </form>
                                    </div>
                                </div>
                            </div>

                            {!showFsChat && (
                                <button
                                    onMouseDown={(e) => {
                                        e.preventDefault();
                                        setIsDragging(true);
                                    }}
                                    onClick={() => {
                                        if (!isDragging) setShowFsChat(true);
                                    }}
                                    className="pointer-events-auto absolute bg-primary/50 backdrop-blur-md border border-primary/50 p-4 rounded-full shadow-2xl hover:bg-primary/80 transition-all group cursor-move select-none"
                                    style={{
                                        right: `${32 + fsChatPos.x}px`,
                                        bottom: `${32 + fsChatPos.y}px`
                                    }}
                                    title="Drag to move, click to chat"
                                >
                                    <svg className="w-6 h-6 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 10h.01M12 10h.01M16 10h.01M9 16H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-5l-5 5v-5z" />
                                    </svg>
                                    {unreadCount > 0 && (
                                        <span className="absolute -top-1 -right-1 flex h-6 w-6 items-center justify-center rounded-full bg-primary text-[10px] font-black text-white shadow-lg border-2 border-dark-900">
                                            +{unreadCount}
                                        </span>
                                    )}
                                </button>
                            )}
                        </div>
                    )}

                </div>



                <div className="mt-8 text-center max-w-4xl px-4 pb-10">
                    <div className="flex flex-col items-center gap-2 mb-2">
                        <h1 className="text-2xl md:text-5xl font-black">{room?.movie_details.title}</h1>
                        {roomStatus && (
                            <div className="bg-primary/10 border border-primary/20 px-4 py-1 rounded-full text-primary text-[10px] font-black tracking-widest uppercase animate-pulse">
                                STATUS: {roomStatus}
                            </div>
                        )}
                        {isHost && (
                            <button
                                onClick={() => {
                                    const status = prompt("Set a status (e.g. 🍕 Pizza Break):");
                                    if (status !== null) {
                                        wsRef.current?.send(JSON.stringify({ action: 'set_status', status }));
                                    }
                                }}
                                className="text-[9px] font-bold text-white/30 hover:text-white transition-colors uppercase tracking-widest"
                            >
                                [ Set Host Status ]
                            </button>
                        )}
                    </div>
                    <p className="text-gray-400 text-sm md:text-base line-clamp-2 italic mb-8">
                        {room?.movie_details.synopsis}
                    </p>

                    {/* TV Show: Seasons & Episodes Sync */}
                    {room?.movie_details.content_type === 'series' && room?.movie_details.metadata?.seasons && (
                        <div className="bg-dark-800/50 rounded-2xl border border-white/5 p-6 backdrop-blur-sm text-left animate-fade-in">
                            <div className="flex items-center justify-between mb-6">
                                <h3 className="text-xl font-bold text-white flex items-center gap-2">
                                    <span className="text-primary text-2xl">▦</span> Sync Episodes
                                </h3>

                                <div className="relative">
                                    <select
                                        value={selectedSeason}
                                        onChange={(e) => handleContentChange(Number(e.target.value), 1)}
                                        className="appearance-none bg-dark-900 border border-white/10 text-white py-2 pl-4 pr-10 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary cursor-pointer font-semibold transition-all hover:bg-dark-700 text-sm"
                                    >
                                        {room.movie_details.metadata?.seasons.map((season: any) => (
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

                            <div className="grid grid-cols-6 sm:grid-cols-8 md:grid-cols-10 gap-2">
                                {Array.from({ length: room.movie_details.metadata?.seasons.find((s: any) => s.season_number === selectedSeason)?.episode_count || 0 }).map((_, idx) => {
                                    const episodeNum = idx + 1;
                                    const isSelected = selectedEpisode === episodeNum;

                                    return (
                                        <button
                                            key={episodeNum}
                                            onClick={() => handleContentChange(selectedSeason, episodeNum)}
                                            className={`h-9 w-9 flex items-center justify-center rounded-lg text-xs font-black transition-all duration-300 border ${isSelected
                                                ? 'bg-primary border-primary text-white shadow-[0_0_15px_rgba(229,9,20,0.3)] z-10 scale-105'
                                                : 'bg-white/5 border-white/10 text-gray-400 hover:bg-white/10 hover:text-white'
                                                }`}
                                        >
                                            {episodeNum}
                                        </button>
                                    );
                                })}
                            </div>
                        </div>
                    )}
                </div>
            </div>

            {/* Sidebar Section */}
            <div className="w-full md:w-96 bg-dark-800 border-l border-white/5 flex flex-col h-[60vh] md:h-[calc(100vh-5rem)]">
                <div className="flex border-b border-white/5">
                    <button
                        onClick={() => setSidebarTab('chat')}
                        className={`flex-1 py-4 text-xs font-black uppercase tracking-widest transition-all ${sidebarTab === 'chat' ? 'text-primary bg-white/5 border-b-2 border-primary' : 'text-gray-500 hover:text-gray-300'}`}
                    >
                        Chat
                    </button>
                    <button
                        onClick={() => setSidebarTab('members')}
                        className={`flex-1 py-4 text-xs font-black uppercase tracking-widest transition-all gap-2 flex items-center justify-center ${sidebarTab === 'members' ? 'text-primary bg-white/5 border-b-2 border-primary' : 'text-gray-500 hover:text-gray-300'}`}
                    >
                        Members <span className="bg-primary/20 text-primary px-1.5 rounded-md text-[9px]">{members.length}</span>
                    </button>
                </div>

                {sidebarTab === 'chat' ? (
                    <>
                        <div
                            ref={scrollRef}
                            className="flex-1 overflow-y-auto p-4 space-y-4 scrollbar-hide"
                        >
                            {messages.map((msg) => {
                                const isMe = msg.user_email === user?.email;
                                const isSystem = msg.user_email === 'System';

                                if (isSystem) {
                                    return (
                                        <div key={msg.id} className="flex justify-center my-2">
                                            <span className="bg-white/5 text-[9px] font-bold text-gray-500 px-3 py-1 rounded-full uppercase tracking-widest border border-white/5">
                                                {msg.message}
                                            </span>
                                        </div>
                                    );
                                }

                                return (
                                    <div key={msg.id} className={`flex flex-col ${isMe ? 'items-end' : 'items-start'}`}>
                                        <div className={`max-w-[85%] p-3 rounded-2xl text-sm relative group ${msg.msg_type === 'progress'
                                            ? 'bg-primary/10 border border-primary/20 text-primary'
                                            : isMe
                                                ? 'bg-primary text-white rounded-tr-none'
                                                : 'bg-white/5 text-gray-200 rounded-tl-none border border-white/5'
                                            }`}>
                                            <div className="flex items-center justify-between gap-4 mb-1">
                                                <p className="text-[10px] font-black uppercase opacity-60">
                                                    {msg.msg_type === 'progress' ? '📡 SYNC PING' : (isMe ? 'You' : (msg.user_email?.split('@')[0] || 'Guest'))}
                                                </p>
                                                <p className="text-[9px] opacity-40 font-bold">{msg.timestamp}</p>
                                            </div>
                                            <p className="leading-relaxed font-bold">{msg.message}</p>

                                            {msg.msg_type === 'progress' && !isMe && msg.time !== undefined && (
                                                <button
                                                    onClick={() => {
                                                        if (videoRef.current) videoRef.current.currentTime = msg.time!;
                                                        estimatedTimeRef.current = msg.time!;
                                                    }}
                                                    className="mt-2 w-full py-2 bg-primary text-white text-[10px] font-black uppercase rounded-xl hover:bg-red-700 transition-all flex items-center justify-center gap-2"
                                                >
                                                    <svg className="w-3 h-3" fill="currentColor" viewBox="0 0 20 20">
                                                        <path d="M10 18a8 8 0 100-16 8 8 0 000 16zM9.555 7.168A1 1 0 008 8v4a1 1 0 001.555.832l3-2a1 1 0 000-1.664l-3-2z" />
                                                    </svg>
                                                    Jump to this time
                                                </button>
                                            )}
                                        </div>
                                    </div>
                                );
                            })}
                            {messages.length === 0 && (
                                <div className="h-full flex flex-col items-center justify-center opacity-20 grayscale">
                                    <svg className="w-16 h-16 mb-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1} d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" />
                                    </svg>
                                    <p className="font-bold">No messages yet</p>
                                </div>
                            )}
                        </div>

                        <div className="p-4 border-t border-white/5 bg-dark-800">
                            {/* EMOJI & PROGRESS BAR */}
                            <div className="flex items-center gap-2 mb-4">
                                <div className="flex-1 flex justify-around bg-white/5 p-2 rounded-xl border border-white/5">
                                    {['❤️', '😂', '😮', '🔥', '👏', '🎬'].map(emoji => (
                                        <button
                                            key={emoji}
                                            onClick={() => wsRef.current?.send(JSON.stringify({ action: 'reaction', emoji }))}
                                            className="text-xl hover:scale-125 transition-transform active:scale-90"
                                        >
                                            {emoji}
                                        </button>
                                    ))}
                                </div>
                                <button
                                    onClick={handleShareProgress}
                                    title="Share My Progress"
                                    className="p-3 rounded-xl bg-primary/10 text-primary border border-primary/20 hover:bg-primary/20 transition-all group"
                                >
                                    <svg className="w-5 h-5 group-hover:scale-110 transition-transform" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M11 5.882V19.24a1.76 1.76 0 01-3.417.592l-2.147-6.15M18 13a3 3 0 100-6M5.436 13.683A4.001 4.001 0 017 6h1.832c4.1 0 7.625-1.234 9.168-3v14c-1.543-1.766-5.067-3-9.168-3H7a3.988 3.988 0 01-1.564-.317z" />
                                    </svg>
                                </button>
                                <button
                                    onClick={handleManualSync}
                                    title="Manual Time Sync (Correction)"
                                    className="p-3 rounded-xl bg-white/5 text-gray-400 border border-white/10 hover:bg-white/10 hover:text-white transition-all group"
                                >
                                    <svg className="w-5 h-5 group-hover:rotate-45 transition-transform" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" />
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
                                    </svg>
                                </button>
                            </div>

                            <form onSubmit={handleSendMessage} className="relative">
                                <input
                                    type="text"
                                    value={newMessage}
                                    onChange={(e) => setNewMessage(e.target.value)}
                                    placeholder="Type a message..."
                                    className="w-full bg-dark-900 border border-white/10 rounded-xl px-4 py-3 text-sm focus:border-primary focus:ring-1 focus:ring-primary transition-all pr-12"
                                />
                                <button
                                    type="submit"
                                    disabled={!newMessage.trim()}
                                    className="absolute right-2 top-1/2 -translate-y-1/2 p-2 text-primary hover:text-primary-hover transition-colors disabled:opacity-30"
                                >
                                    <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 20 20">
                                        <path d="M10.894 2.553a1 1 0 00-1.788 0l-7 14a1 1 0 001.169 1.409l5-1.429A1 1 0 009 15.571V11a1 1 0 112 0v4.571a1 1 0 00.725.962l5 1.428a1 1 0 001.17-1.408l-7-14z" />
                                    </svg>
                                </button>
                            </form>
                        </div>
                    </>
                ) : (
                    <div className="flex-1 overflow-y-auto p-6 space-y-4">
                        <div className="flex items-center justify-between mb-4">
                            <div className="text-[10px] font-black uppercase text-gray-500 tracking-widest">Active Members ({members.length})</div>
                            {isHost && (
                                <button
                                    onClick={() => setShowPollCreator(true)}
                                    className="text-[9px] font-black bg-primary text-white px-3 py-1 rounded-full uppercase tracking-tighter hover:scale-105 transition-transform"
                                >
                                    + New Poll
                                </button>
                            )}
                        </div>
                        {members.map((member, i) => (
                            <div key={i} className="flex items-center gap-3 bg-white/5 p-3 rounded-xl border border-white/5">
                                <div className="w-8 h-8 rounded-full bg-primary/20 flex items-center justify-center text-primary font-black text-xs uppercase">
                                    {member.substring(0, 1)}
                                </div>
                                <div className="flex-1 overflow-hidden">
                                    <p className="text-sm font-bold truncate">{member}</p>
                                    <p className="text-[10px] text-gray-500 font-bold uppercase tracking-tighter">
                                        {member.toLowerCase() === room?.host_email?.toLowerCase() ? 'Party Leader' : 'Watcher'}
                                    </p>
                                </div>
                                <div className="flex items-center gap-2">
                                    {member.toLowerCase() !== user?.email?.toLowerCase() && (
                                        <button
                                            onClick={() => handlePingUser(member)}
                                            className="p-1.5 rounded-full bg-white/5 text-gray-400 hover:text-primary hover:bg-primary/10 transition-all"
                                            title="Request Progress (Ping)"
                                        >
                                            <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 17h5l-1.405-1.405A2.032 2.032 0 0118 14.158V11a6.002 6.002 0 00-4-5.659V5a2 2 0 10-4 0v.341C7.67 6.165 6 8.388 6 11v3.159c0 .538-.214 1.055-.595 1.436L4 17h5m6 0v1a3 3 0 11-6 0v-1m6 0H9" />
                                            </svg>
                                        </button>
                                    )}
                                    <div className="w-2 h-2 rounded-full bg-green-500 animate-pulse" />
                                </div>
                            </div>
                        ))}
                    </div>
                )}
            </div>
            {/* POLL CREATOR MODAL */}
            {showPollCreator && (
                <div className="fixed inset-0 z-[100] flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm animate-fade-in">
                    <div className="bg-dark-800 border border-white/10 p-8 rounded-3xl shadow-2xl w-full max-w-md animate-scale-in">
                        <div className="flex justify-between items-center mb-6">
                            <h2 className="text-xl font-black uppercase tracking-widest">Create New Poll</h2>
                            <button onClick={() => setShowPollCreator(false)} className="text-gray-500 hover:text-white">
                                <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                                </svg>
                            </button>
                        </div>
                        <form onSubmit={(e) => {
                            e.preventDefault();
                            const form = e.target as HTMLFormElement;
                            const question = (form.elements.namedItem('question') as HTMLInputElement).value;
                            const options = [
                                (form.elements.namedItem('opt1') as HTMLInputElement).value,
                                (form.elements.namedItem('opt2') as HTMLInputElement).value,
                                (form.elements.namedItem('opt3') as HTMLInputElement).value,
                                (form.elements.namedItem('opt4') as HTMLInputElement).value
                            ].filter(o => o.trim());
                            if (question && options.length >= 2) {
                                handleCreatePoll(question, options);
                            } else {
                                alert("Please enter a question and at least 2 options.");
                            }
                        }} className="space-y-4">
                            <div>
                                <label className="block text-[10px] font-black uppercase text-gray-500 mb-2 tracking-widest">Question</label>
                                <input name="question" required placeholder="e.g. Is this scene scary?" className="w-full bg-dark-900 border border-white/10 rounded-xl px-4 py-3 text-sm focus:border-primary focus:ring-1 focus:ring-primary outline-none transition-all" />
                            </div>
                            <div className="space-y-2">
                                <label className="block text-[10px] font-black uppercase text-gray-500 mb-2 tracking-widest">Options (Min 2)</label>
                                <input name="opt1" required placeholder="Option 1" className="w-full bg-dark-900 border border-white/10 rounded-xl px-4 py-2 text-sm focus:border-primary outline-none" />
                                <input name="opt2" required placeholder="Option 2" className="w-full bg-dark-900 border border-white/10 rounded-xl px-4 py-2 text-sm focus:border-primary outline-none" />
                                <input name="opt3" placeholder="Option 3 (Optional)" className="w-full bg-dark-900 border border-white/10 rounded-xl px-4 py-2 text-sm focus:border-primary outline-none" />
                                <input name="opt4" placeholder="Option 4 (Optional)" className="w-full bg-dark-900 border border-white/10 rounded-xl px-4 py-2 text-sm focus:border-primary outline-none" />
                            </div>
                            <button type="submit" className="w-full bg-primary hover:bg-primary-hover text-white font-black py-4 rounded-xl uppercase tracking-widest transition-all mt-4">
                                Launch Party Poll
                            </button>
                        </form>
                    </div>
                </div>
            )}
        </div>
    );
};
