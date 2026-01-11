import React, { useState } from 'react';
import { Share2 } from 'lucide-react';
import { ShareModal } from './ShareModal';
import type { Movie } from '../types';

interface ShareButtonProps {
    movie: Movie;
    className?: string;
    iconSize?: number;
    showLabel?: boolean;
}

export const ShareButton: React.FC<ShareButtonProps> = ({
    movie,
    className = "",
    iconSize = 16,
    showLabel = false
}) => {
    const [isModalOpen, setIsModalOpen] = useState(false);

    const shareUrl = `${window.location.origin}/watch/${movie.imdb_id}`;
    const shareTitle = `Watch ${movie.title} on StreamFlix`;
    const shareText = `Check out "${movie.title}" (${movie.year}) on StreamFlix!`;

    const handleShare = async (e: React.MouseEvent) => {
        e.stopPropagation();

        if (navigator.share) {
            try {
                await navigator.share({
                    title: shareTitle,
                    text: shareText,
                    url: shareUrl,
                });
            } catch (err) {
                console.log('Share API failed or cancelled', err);
                setIsModalOpen(true);
            }
        } else {
            setIsModalOpen(true);
        }
    };

    return (
        <>
            <button
                onClick={handleShare}
                className={className}
                title="Share"
            >
                <Share2 size={iconSize} />
                {showLabel && <span className="text-xs font-bold uppercase tracking-wider">Share</span>}
            </button>

            <ShareModal
                isOpen={isModalOpen}
                onClose={() => setIsModalOpen(false)}
                title={movie.title}
                url={shareUrl}
            />
        </>
    );
};
