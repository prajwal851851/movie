import React, { useState, useEffect } from 'react';
import { apiService } from '../services/api.service';
import type { Review } from '../types';
import { useAuth } from '../context/AuthContext';

interface ReviewSectionProps {
    imdbId: string;
    reviews: Review[];
    onReviewAdded: () => void;
}

export const ReviewSection: React.FC<ReviewSectionProps> = ({ imdbId, reviews: initialReviews, onReviewAdded }) => {
    const { user } = useAuth();
    const [rating, setRating] = useState(5);
    const [comment, setComment] = useState('');
    const [submitting, setSubmitting] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [editingReviewId, setEditingReviewId] = useState<number | null>(null);
    const [editRating, setEditRating] = useState(5);
    const [editComment, setEditComment] = useState('');
    const [tmdbReviews, setTmdbReviews] = useState<any[]>([]);
    const [sortOrder, setSortOrder] = useState<'newest' | 'oldest'>('newest');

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

    // Merge local and TMDB reviews
    const allReviews = [
        ...initialReviews,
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
            setError(err.message || 'Failed to post review');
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
            setError(err.message || 'Failed to update review');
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
            setError(err.message || 'Failed to delete review');
        } finally {
            setSubmitting(false);
        }
    };

    return (
        <div className="mt-12 bg-dark-800/50 backdrop-blur-md rounded-3xl p-8 border border-white/5">
            <h2 className="text-2xl font-bold text-white mb-8 flex items-center gap-4">
                <span className="text-yellow-400">⭐</span>
                <div className="flex flex-col">
                    <span>Community Reviews</span>
                    {allReviews.length > 0 && (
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
                    <select
                        value={sortOrder}
                        onChange={(e) => setSortOrder(e.target.value as 'newest' | 'oldest')}
                        className="bg-white/5 border border-white/10 rounded-lg px-3 py-1.5 text-sm text-white focus:ring-2 focus:ring-primary/50 focus:border-primary transition-all"
                    >
                        <option value="newest">Newest First</option>
                        <option value="oldest">Oldest First</option>
                    </select>
                    <span className="text-sm font-normal text-dark-400 bg-white/5 px-4 py-1 rounded-full border border-white/5">
                        {allReviews.length} {allReviews.length === 1 ? 'Review' : 'Reviews'}
                    </span>
                </div>
            </h2>

            {/* Review Form */}
            {user ? (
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
            )}

            {/* Review List */}
            <div className="space-y-6 max-h-[500px] overflow-y-auto pr-6 custom-scrollbar scroll-smooth">
                {sortedReviews.length > 0 ? (
                    sortedReviews.map((review) => (
                        <div key={review.id} className="bg-white/5 rounded-2xl p-6 border border-white/5 animate-fade-in group hover:bg-white/[0.07] transition-all">
                            <div className="flex justify-between items-start mb-4">
                                <div className="flex items-center gap-3">
                                    <div className="w-10 h-10 rounded-full bg-gradient-to-br from-primary to-purple-600 flex items-center justify-center text-white font-bold text-lg shadow-lg">
                                        {(review.user_name || review.user_email || 'U')[0].toUpperCase()}
                                    </div>
                                    <div>
                                        <h4 className="text-white font-bold">
                                            {review.user_name || review.user_email.split('@')[0]}
                                        </h4>
                                        <div className="flex items-center gap-2">
                                            <div className="flex text-yellow-400 text-xs">
                                                {Array.from({ length: 5 }).map((_, i) => (
                                                    <span key={i} className={i < review.rating ? '' : 'text-dark-600'}>★</span>
                                                ))}
                                            </div>
                                            <span className="text-dark-500 text-[10px]">•</span>
                                            <span className="text-dark-500 text-xs">
                                                {new Date(review.created_at).toLocaleDateString(undefined, {
                                                    year: 'numeric',
                                                    month: 'short',
                                                    day: 'numeric'
                                                })}
                                            </span>
                                        </div>
                                    </div>
                                </div>
                                {user && review.id > 0 && (user.id === review.user || user.email === review.user_email) && (
                                    <div className="flex gap-2">
                                        <button
                                            onClick={() => handleEdit(review)}
                                            className="text-gray-400 hover:text-white transition-colors p-2 bg-white/5 rounded-lg hover:bg-white/10"
                                            title="Edit Review"
                                        >
                                            <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
                                            </svg>
                                        </button>
                                        <button
                                            onClick={() => handleDelete(review.id)}
                                            className="text-gray-400 hover:text-primary transition-colors p-2 bg-white/5 rounded-lg hover:bg-white/10"
                                            title="Delete Review"
                                        >
                                            <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-4v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                                            </svg>
                                        </button>
                                    </div>
                                )}
                            </div>

                            {editingReviewId === review.id ? (
                                <form onSubmit={handleUpdate} className="mt-4 animate-fade-in">
                                    <div className="flex items-center gap-4 mb-3">
                                        <div className="flex gap-1">
                                            {[1, 2, 3, 4, 5].map((star) => (
                                                <button
                                                    key={star}
                                                    type="button"
                                                    onClick={() => setEditRating(star)}
                                                    className={`text-xl transition-all hover:scale-125 ${star <= editRating ? 'text-yellow-400' : 'text-dark-500'}`}
                                                >
                                                    ★
                                                </button>
                                            ))}
                                        </div>
                                    </div>
                                    <textarea
                                        value={editComment}
                                        onChange={(e) => setEditComment(e.target.value)}
                                        className="w-full bg-dark-900/50 border border-primary/30 rounded-xl p-4 text-white placeholder-dark-500 focus:ring-2 focus:ring-primary/50 focus:border-primary transition-all resize-none h-24 mb-3"
                                        required
                                    />
                                    <div className="flex gap-3">
                                        <button
                                            type="submit"
                                            disabled={submitting}
                                            className="bg-primary hover:bg-primary-hover text-white px-6 py-2 rounded-lg font-bold transition-all text-sm"
                                        >
                                            Save Changes
                                        </button>
                                        <button
                                            type="button"
                                            onClick={() => setEditingReviewId(null)}
                                            className="bg-white/10 hover:bg-white/20 text-white px-6 py-2 rounded-lg font-bold transition-all text-sm"
                                        >
                                            Cancel
                                        </button>
                                    </div>
                                </form>
                            ) : (
                                <p className="text-dark-200 leading-relaxed italic border-l-2 border-primary/30 pl-4 py-1">
                                    "{review.comment}"
                                </p>
                            )}
                        </div>
                    ))
                ) : (
                    <div className="text-center py-12 text-dark-500">
                        <span className="text-4xl block mb-4">🎭</span>
                        <p>No reviews yet. Be the first to share your thoughts!</p>
                    </div>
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
