import React, { useState, useEffect } from 'react';
import { apiService } from '../services/api.service';
import type { Review } from '../types';
import { useAuth } from '../context/AuthContext';

interface ReviewSectionProps {
    imdbId: string;
    onReviewAdded: () => void;
}

export const ReviewSection: React.FC<ReviewSectionProps> = ({ imdbId, onReviewAdded }) => {
    const { user } = useAuth();
    const [rating, setRating] = useState(5);
    const [comment, setComment] = useState('');
    const [submitting, setSubmitting] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [editingReviewId, setEditingReviewId] = useState<number | null>(null);
    const [editRating, setEditRating] = useState(5);
    const [editComment, setEditComment] = useState('');
    const [tmdbReviews, setTmdbReviews] = useState<any[]>([]);
    const [localReviews, setLocalReviews] = useState<Review[]>([]);
    const [sortOrder, setSortOrder] = useState<'newest' | 'oldest'>('newest');
    const [activeTab, setActiveTab] = useState<'reviews' | 'discussions'>('reviews');
    const [tmdbDiscussions, setTmdbDiscussions] = useState<any[]>([]);
    const [loadingDiscussions, setLoadingDiscussions] = useState(false);
    const [expandedThread, setExpandedThread] = useState<string | null>(null);
    const [threadReplies, setThreadReplies] = useState<any[]>([]);
    const [loadingReplies, setLoadingReplies] = useState(false);

    // Fetch local database reviews on mount
    useEffect(() => {
        const fetchLocalReviews = async () => {
            try {
                const data = await apiService.getReviews(imdbId);
                setLocalReviews(data || []);
            } catch (error) {
                console.log('Failed to fetch local reviews:', error);
                // Silent fail - not critical
            }
        };

        fetchLocalReviews();
    }, [imdbId]);

    // Fetch TMDB reviews on mount
    useEffect(() => {
        const fetchTmdbReviews = async () => {
            try {
                const data = await apiService.getTmdbReviews(imdbId);
                setTmdbReviews(data.reviews || []);
            } catch (error) {
                console.log('Failed to fetch TMDB reviews:', error);
                // Silent fail - not critical
            }
        };

        fetchTmdbReviews();
    }, [imdbId]);

    // Fetch TMDB discussions when tab switched
    useEffect(() => {
        if (activeTab === 'discussions' && tmdbDiscussions.length === 0) {
            const fetchDiscussions = async () => {
                setLoadingDiscussions(true);
                try {
                    const data = await apiService.getTmdbDiscussions(imdbId);
                    setTmdbDiscussions(data.discussions || []);
                } catch (error) {
                    console.log('Failed to fetch TMDB discussions:', error);
                } finally {
                    setLoadingDiscussions(false);
                }
            };
            fetchDiscussions();
        }
    }, [activeTab, imdbId, tmdbDiscussions.length]);

    const handleThreadClick = async (thread: any) => {
        if (expandedThread === thread.link) {
            setExpandedThread(null);
            return;
        }

        setExpandedThread(thread.link);
        setThreadReplies([]);
        setLoadingReplies(true);

        try {
            // Extract path from link if it's a full URL
            const url = new URL(thread.link);
            const path = url.pathname;
            const data = await apiService.getTmdbThreadReplies(path);
            setThreadReplies(data.replies || []);
        } catch (error) {
            console.error('Failed to fetch replies:', error);
            // Fallback: try using original link if URL parsing fails
            try {
                const data = await apiService.getTmdbThreadReplies(thread.link);
                setThreadReplies(data.replies || []);
            } catch (e) {
                console.error('Final fallback failed:', e);
            }
        } finally {
            setLoadingReplies(false);
        }
    };

    // Merge local and TMDB reviews
    const allReviews = [
        ...localReviews,
        ...tmdbReviews.map((review, index) => ({
            id: -(index + 1), // Negative IDs for TMDB reviews
            movie: imdbId,
            user: 0,
            user_email: '',
            user_name: review.user_name,
            rating: review.rating,
            comment: review.comment,
            created_at: review.created_at,
            updated_at: review.created_at,
        }))
    ];

    // Sort reviews based on selected order
    const sortedReviews = [...allReviews].sort((a, b) => {
        const dateA = new Date(a.created_at).getTime();
        const dateB = new Date(b.created_at).getTime();
        return sortOrder === 'newest' ? dateB - dateA : dateA - dateB;
    });

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        if (!user) {
            setError('Please login to leave a review');
            return;
        }

        try {
            setSubmitting(true);
            setError(null);
            await apiService.postReview({
                movie: imdbId,
                rating,
                comment
            });
            setComment('');
            onReviewAdded();
        } catch (err: any) {
            console.error('❌ Review Submission Error:', err);
            // If it's an object with a 'detail' or 'message' field, try to show that
            const msg = err.response?.data?.detail || err.response?.data?.error || err.message || 'Failed to post review';
            setError(msg);
        } finally {
            setSubmitting(false);
        }
    };

    const handleEdit = (review: Review) => {
        setEditingReviewId(review.id);
        setEditRating(review.rating);
        setEditComment(review.comment);
    };

    const handleUpdate = async (e: React.FormEvent) => {
        e.preventDefault();
        if (!editingReviewId) return;

        try {
            setSubmitting(true);
            setError(null);
            await apiService.updateReview(editingReviewId, {
                rating: editRating,
                comment: editComment
            });
            setEditingReviewId(null);
            onReviewAdded();
        } catch (err: any) {
            console.error('❌ Review Update Error:', err);
            const msg = err.response?.data?.detail || err.response?.data?.error || err.message || 'Failed to update review';
            setError(msg);
        } finally {
            setSubmitting(false);
        }
    };

    const handleDelete = async (id: number) => {
        if (!window.confirm('Are you sure you want to delete this review?')) return;

        try {
            setSubmitting(true);
            setError(null);
            await apiService.deleteReview(id);
            onReviewAdded();
        } catch (err: any) {
            console.error('❌ Review Deletion Error:', err);
            const msg = err.response?.data?.detail || err.response?.data?.error || err.message || 'Failed to delete review';
            setError(msg);
        } finally {
            setSubmitting(false);
        }
    };

    return (
        <div className="mt-12 bg-dark-800/50 backdrop-blur-md rounded-3xl p-8 border border-white/5">
            <div className="flex items-center gap-6 mb-8 border-b border-white/10">
                <button
                    onClick={() => setActiveTab('reviews')}
                    className={`pb-4 text-xl font-bold transition-all relative ${activeTab === 'reviews' ? 'text-white' : 'text-dark-400 hover:text-white'}`}
                >
                    Reviews
                    {activeTab === 'reviews' && <div className="absolute bottom-0 left-0 right-0 h-1 bg-primary rounded-full" />}
                </button>
                <button
                    onClick={() => setActiveTab('discussions')}
                    className={`pb-4 text-xl font-bold transition-all relative ${activeTab === 'discussions' ? 'text-white' : 'text-dark-400 hover:text-white'}`}
                >
                    Discussions
                    {activeTab === 'discussions' && <div className="absolute bottom-0 left-0 right-0 h-1 bg-primary rounded-full" />}
                </button>
            </div>

            <h2 className="text-2xl font-bold text-white mb-8 flex items-center gap-4">
                <span className="text-yellow-400">⭐</span>
                <div className="flex flex-col">
                    <span>{activeTab === 'reviews' ? 'Community Reviews' : 'Community Discussions'}</span>
                    {activeTab === 'reviews' && allReviews.length > 0 && (
                        <div className="flex items-center gap-2 mt-1">
                            <div className="flex text-yellow-500 text-xs">
                                {Array.from({ length: 5 }).map((_, i) => {
                                    const avg = allReviews.reduce((acc, r) => acc + r.rating, 0) / allReviews.length;
                                    return <span key={i} className={i < Math.round(avg) ? '' : 'text-dark-600'}>★</span>;
                                })}
                            </div>
                            <span className="text-dark-400 text-xs font-medium">
                                {(allReviews.reduce((acc, r) => acc + r.rating, 0) / allReviews.length).toFixed(1)} / 5.0
                            </span>
                        </div>
                    )}
                </div>
                <div className="ml-auto flex items-center gap-3">
                    {activeTab === 'reviews' && (
                        <select
                            value={sortOrder}
                            onChange={(e) => setSortOrder(e.target.value as 'newest' | 'oldest')}
                            className="bg-white/5 border border-white/10 rounded-lg px-3 py-1.5 text-sm text-white focus:ring-2 focus:ring-primary/50 focus:border-primary transition-all"
                        >
                            <option value="newest">Newest First</option>
                            <option value="oldest">Oldest First</option>
                        </select>
                    )}
                    <span className="text-sm font-normal text-dark-400 bg-white/5 px-4 py-1 rounded-full border border-white/5">
                        {activeTab === 'reviews' ? allReviews.length : tmdbDiscussions.length} {activeTab === 'reviews' ? (allReviews.length === 1 ? 'Review' : 'Reviews') : (tmdbDiscussions.length === 1 ? 'Thread' : 'Threads')}
                    </span>
                </div>
            </h2>

            {/* Review Form - Only show in Reviews tab */}
            {activeTab === 'reviews' && (
                user ? (
                    <form onSubmit={handleSubmit} className="mb-12 bg-white/5 rounded-2xl p-6 border border-white/5">
                        <div className="flex items-center gap-4 mb-4">
                            <div className="flex gap-1">
                                {[1, 2, 3, 4, 5].map((star) => (
                                    <button
                                        key={star}
                                        type="button"
                                        onClick={() => setRating(star)}
                                        className={`text-2xl transition-all hover:scale-125 ${star <= rating ? 'text-yellow-400' : 'text-dark-500'
                                            }`}
                                    >
                                        ★
                                    </button>
                                ))}
                            </div>
                            <span className="text-sm font-bold text-yellow-400/80 uppercase tracking-widest">
                                {rating === 5 ? 'Masterpiece' : rating === 4 ? 'Great' : rating === 3 ? 'Good' : rating === 2 ? 'Meh' : 'Avoid'}
                            </span>
                        </div>

                        <textarea
                            value={comment}
                            onChange={(e) => setComment(e.target.value)}
                            placeholder="Write your thoughts about this movie..."
                            className="w-full bg-dark-900/50 border border-white/10 rounded-xl p-4 text-white placeholder-dark-500 focus:ring-2 focus:ring-primary/50 focus:border-primary transition-all resize-none h-24 mb-4"
                            required
                        />

                        {error && <p className="text-red-500 text-sm mb-4 bg-red-500/10 p-3 rounded-lg border border-red-500/20">{error}</p>}

                        <button
                            type="submit"
                            disabled={submitting}
                            className="bg-primary hover:bg-primary-hover text-white px-8 py-3 rounded-xl font-bold transition-all hover:scale-105 active:scale-95 disabled:opacity-50 disabled:scale-100 flex items-center gap-2"
                        >
                            {submitting ? (
                                <div className="w-5 h-5 border-2 border-white/20 border-t-white rounded-full animate-spin" />
                            ) : null}
                            {submitting ? 'Posting...' : 'Post Review'}
                        </button>
                    </form>
                ) : (
                    <div className="mb-12 bg-white/5 rounded-2xl p-8 border border-white/5 text-center">
                        <p className="text-dark-300 mb-4">You need to be logged in to share your thoughts!</p>
                        <button
                            onClick={() => window.location.href = '/login'}
                            className="bg-white/10 hover:bg-white/20 text-white px-8 py-2 rounded-full font-bold transition-all"
                        >
                            Sign In to Review
                        </button>
                    </div>
                )
            )}

            {/* Content List */}
            <div className="space-y-6 max-h-[600px] overflow-y-auto pr-6 custom-scrollbar scroll-smooth">
                {activeTab === 'reviews' ? (
                    sortedReviews.length > 0 ? (
                        sortedReviews.map((review) => (
                            <div key={review.id} className="bg-white/5 rounded-2xl p-6 border border-white/5 animate-fade-in group hover:bg-white/[0.07] transition-all">
                                {/* Review content... same as before */}
                                <div className="flex justify-between items-start mb-4">
                                    <div className="flex items-center gap-3">
                                        <div className="w-10 h-10 rounded-full bg-primary/20 flex items-center justify-center text-primary font-bold border border-primary/20 group-hover:scale-110 transition-transform">
                                            {review.user_name.charAt(0).toUpperCase()}
                                        </div>
                                        <div>
                                            <div className="text-white font-bold flex items-center gap-2">
                                                {review.user_name}
                                            </div>
                                            <div className="flex text-yellow-500 text-[10px] gap-0.5 mt-0.5">
                                                {Array.from({ length: 5 }).map((_, i) => (
                                                    <span key={i}>{i < review.rating ? '★' : '☆'}</span>
                                                ))}
                                                <span className="text-dark-400 ml-1">
                                                    {new Date(review.created_at).toLocaleDateString()}
                                                </span>
                                            </div>
                                        </div>
                                    </div>

                                    {review.id > 0 && user && (user.email === review.user_email || user.is_staff) && (
                                        <div className="flex gap-2">
                                            <button
                                                onClick={() => handleEdit(review)}
                                                className="text-dark-400 hover:text-white transition-colors"
                                            >
                                                Edit
                                            </button>
                                            <button
                                                onClick={() => handleDelete(review.id)}
                                                className="text-red-500/50 hover:text-red-500 transition-colors"
                                            >
                                                Delete
                                            </button>
                                        </div>
                                    )}
                                </div>

                                {editingReviewId === review.id ? (
                                    <div className="space-y-4">
                                        {/* Edit form... */}
                                        <div className="flex gap-2">
                                            {[1, 2, 3, 4, 5].map((s) => (
                                                <button
                                                    key={s}
                                                    type="button"
                                                    onClick={() => setEditRating(s)}
                                                    className={`text-2xl transition-all ${s <= editRating ? 'text-yellow-500 scale-110' : 'text-dark-600 grayscale'}`}
                                                >
                                                    ★
                                                </button>
                                            ))}
                                        </div>
                                        <textarea
                                            value={editComment}
                                            onChange={(e) => setEditComment(e.target.value)}
                                            className="w-full bg-dark-900/50 border border-white/10 rounded-xl p-4 text-white focus:ring-2 focus:ring-primary/50 outline-none min-h-[100px]"
                                        />
                                        <div className="flex gap-3">
                                            <button
                                                onClick={(e) => handleUpdate(e)}
                                                className="bg-primary text-white px-6 py-2 rounded-xl font-bold hover:bg-primary-dark transition-all"
                                            >
                                                Save Changes
                                            </button>
                                            <button
                                                onClick={() => setEditingReviewId(null)}
                                                className="bg-white/5 text-white px-6 py-2 rounded-xl font-bold hover:bg-white/10 transition-all"
                                            >
                                                Cancel
                                            </button>
                                        </div>
                                    </div>
                                ) : (
                                    <p className="text-gray-300 leading-relaxed italic">{review.comment}</p>
                                )}
                            </div>
                        ))
                    ) : (
                        <div className="text-center py-12 bg-white/5 rounded-3xl border border-white/5">
                            <div className="text-4xl mb-4">✍️</div>
                            <h3 className="text-xl font-bold text-white mb-2">No reviews yet</h3>
                            <p className="text-dark-400">Be the first to share your thoughts!</p>
                        </div>
                    )
                ) : (
                    /* Discussions Tab */
                    loadingDiscussions ? (
                        <div className="flex flex-col items-center justify-center py-12 animate-pulse">
                            <div className="w-12 h-12 border-4 border-primary/20 border-t-primary rounded-full animate-spin mb-4" />
                            <p className="text-dark-400">Fetching conversations...</p>
                        </div>
                    ) : tmdbDiscussions.length > 0 ? (
                        tmdbDiscussions.map((thread, index) => (
                            <div
                                key={index}
                                onClick={() => handleThreadClick(thread)}
                                className="block bg-white/5 rounded-2xl p-6 border border-white/5 animate-fade-in group hover:bg-white/[0.07] hover:border-primary/30 transition-all relative overflow-hidden cursor-pointer"
                            >
                                <div className="absolute top-0 right-0 w-24 h-24 bg-primary/5 -mr-12 -mt-12 rounded-full blur-2xl group-hover:bg-primary/10 transition-all" />

                                <div className="flex justify-between items-start">
                                    <div className="flex-1">
                                        <div className="flex items-center gap-3 mb-2">
                                            <span className="text-[10px] px-2 py-0.5 bg-primary/20 text-primary rounded-full border border-primary/30 font-bold uppercase tracking-wider">
                                                Discussion
                                            </span>
                                            <span className="text-dark-400 text-xs">{thread.date}</span>
                                        </div>
                                        <h3 className="text-lg font-bold text-white group-hover:text-primary transition-colors mb-2 line-clamp-2">
                                            {thread.title}
                                        </h3>
                                        <div className="flex items-center gap-2 text-sm text-dark-400">
                                            <div className="w-6 h-6 rounded-full bg-white/10 flex items-center justify-center text-[10px] font-bold">
                                                {thread.author.charAt(0).toUpperCase()}
                                            </div>
                                            <span>{thread.author}</span>
                                        </div>
                                        <div className="mt-3 text-[11px] font-bold text-primary flex items-center gap-1.5 group-hover:translate-x-1 transition-transform">
                                            {expandedThread === thread.link ? 'HIDE REPLIES' : 'VIEW REPLIES'}
                                            <svg className={`w-3 h-3 transition-transform ${expandedThread === thread.link ? 'rotate-180' : ''}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={3} d="M19 9l-7 7-7-7" />
                                            </svg>
                                        </div>
                                    </div>

                                    <div className="flex flex-col items-center justify-center bg-white/10 px-4 py-2 rounded-xl min-w-[70px]">
                                        <span className="text-xl font-black text-white">{thread.replies}</span>
                                        <span className="text-[10px] text-dark-400 uppercase font-bold tracking-tighter">Replies</span>
                                    </div>
                                </div>

                                {/* Expanded Replies Section */}
                                {expandedThread === thread.link && (
                                    <div className="mt-6 pt-6 border-t border-white/10 space-y-4 animate-slide-up">
                                        {loadingReplies ? (
                                            <div className="flex items-center justify-center py-4">
                                                <div className="w-6 h-6 border-2 border-primary/20 border-t-primary rounded-full animate-spin" />
                                            </div>
                                        ) : threadReplies.length > 0 ? (
                                            threadReplies.map((reply, rid) => (
                                                <div key={rid} className="bg-white/5 rounded-xl p-4 border border-white/5">
                                                    <div className="flex items-center gap-2 mb-2">
                                                        <div className="w-6 h-6 rounded-full bg-primary/20 flex items-center justify-center text-[10px] font-bold text-primary">
                                                            {reply.author.charAt(0).toUpperCase()}
                                                        </div>
                                                        <span className="text-xs font-bold text-white">{reply.author}</span>
                                                        <span className="text-[10px] text-dark-400 ml-auto">{reply.date}</span>
                                                    </div>
                                                    <p className="text-sm text-dark-200 leading-relaxed">{reply.content}</p>
                                                </div>
                                            ))
                                        ) : (
                                            <p className="text-center text-sm text-dark-400 py-4">No expanded content available.</p>
                                        )}
                                    </div>
                                )}
                            </div>
                        ))
                    ) : (
                        <div className="text-center py-12 bg-white/5 rounded-3xl border border-white/5">
                            <div className="text-4xl mb-4">💬</div>
                            <h3 className="text-xl font-bold text-white mb-2">No discussions found</h3>
                            <p className="text-dark-400">There are no forum threads for this title yet.</p>
                        </div>
                    )
                )}
            </div>

            <style dangerouslySetInnerHTML={{
                __html: `
                .custom-scrollbar::-webkit-scrollbar {
                    width: 8px;
                }
                .custom-scrollbar::-webkit-scrollbar-track {
                    background: rgba(255, 255, 255, 0.05);
                    border-radius: 10px;
                }
                .custom-scrollbar::-webkit-scrollbar-thumb {
                    background: #E50914;
                    border-radius: 10px;
                    border: 2px solid transparent;
                    background-clip: content-box;
                }
                .custom-scrollbar::-webkit-scrollbar-thumb:hover {
                    background: #ff0f1a;
                    background-clip: content-box;
                }
            `}} />
        </div>
    );
};
