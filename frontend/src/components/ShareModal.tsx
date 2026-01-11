import React, { useEffect } from 'react';
import { createPortal } from 'react-dom';
import { X, Send, Link as LinkIcon, MessageCircle, Mail, Facebook } from 'lucide-react';

interface ShareModalProps {
    isOpen: boolean;
    onClose: () => void;
    title: string;
    url: string;
}

export const ShareModal: React.FC<ShareModalProps> = ({ isOpen, onClose, title, url }) => {
    useEffect(() => {
        if (isOpen) {
            document.body.style.overflow = 'hidden';
        } else {
            document.body.style.overflow = 'unset';
        }
        return () => {
            document.body.style.overflow = 'unset';
        };
    }, [isOpen]);

    if (!isOpen) return null;

    const shareOptions = [
        {
            name: 'WhatsApp',
            icon: <MessageCircle className="w-6 h-6" />,
            color: 'bg-green-500',
            url: `https://wa.me/?text=${encodeURIComponent(`${title}: ${url}`)}`
        },
        {
            name: 'Messenger',
            icon: <Send className="w-6 h-6" />,
            color: 'bg-blue-600',
            url: `fb-messenger://share/?link=${encodeURIComponent(url)}&app_id=123456789` // Messenger web is tricky, mobile uses custom scheme or FB share
        },
        {
            name: 'Facebook',
            icon: <Facebook className="w-6 h-6" />,
            color: 'bg-blue-700',
            url: `https://www.facebook.com/sharer/sharer.php?u=${encodeURIComponent(url)}`
        },
        {
            name: 'Email',
            icon: <Mail className="w-6 h-6" />,
            color: 'bg-gray-600',
            url: `mailto:?subject=${encodeURIComponent(title)}&body=${encodeURIComponent(`Check this out: ${url}`)}`
        }
    ];

    const copyToClipboard = () => {
        navigator.clipboard.writeText(url);
        // We could add a toast here if available, but for now alerted by UI change or simple alert
        alert('Link copied to clipboard!');
    };

    return createPortal(
        <div className="fixed inset-0 z-[100] flex items-center justify-center p-4">
            <div
                className="absolute inset-0 bg-black/80 backdrop-blur-sm"
                onClick={onClose}
            />
            <div className="relative w-full max-w-sm bg-dark-800 border border-white/10 rounded-3xl shadow-2xl overflow-hidden animate-scale-in">
                <div className="p-6 border-b border-white/5 flex items-center justify-between">
                    <h3 className="text-xl font-bold text-white">Share Content</h3>
                    <button
                        onClick={onClose}
                        className="p-2 text-gray-400 hover:text-white transition-colors"
                    >
                        <X size={20} />
                    </button>
                </div>

                <div className="p-6 space-y-6">
                    <div className="grid grid-cols-4 gap-4">
                        {shareOptions.map((option) => (
                            <a
                                key={option.name}
                                href={option.url}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="flex flex-col items-center gap-2 group"
                            >
                                <div className={`w-12 h-12 ${option.color} rounded-2xl flex items-center justify-center text-white shadow-lg group-hover:scale-110 transition-transform`}>
                                    {option.icon}
                                </div>
                                <span className="text-[10px] font-bold text-gray-400 uppercase tracking-wider">{option.name}</span>
                            </a>
                        ))}
                    </div>

                    <div className="space-y-2">
                        <p className="text-xs font-bold text-gray-500 uppercase tracking-widest pl-1">Copy Link</p>
                        <div className="flex items-center gap-2 bg-black/40 border border-white/5 rounded-2xl p-2 pl-4">
                            <span className="flex-1 text-xs text-gray-400 truncate">{url}</span>
                            <button
                                onClick={copyToClipboard}
                                className="p-3 bg-primary text-white rounded-xl hover:bg-red-700 transition-all active:scale-95"
                                title="Copy Link"
                            >
                                <LinkIcon size={16} />
                            </button>
                        </div>
                    </div>
                </div>
            </div>
        </div>,
        document.body
    );
};
