import React, { useState, useRef, useEffect } from 'react';
import { createPortal } from 'react-dom';
import { X, Send, Bot, User, Sparkles, RefreshCw } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { apiService } from '../services/api.service';
import './AIChatBot.css';

interface Message {
    role: 'user' | 'bot';
    text: string;
}

type ChatMode = 'normal' | 'violent' | null;

export const AIChatBot: React.FC = () => {
    const navigate = useNavigate();
    const [isOpen, setIsOpen] = useState(false);
    const [chatMode, setChatMode] = useState<ChatMode>(null);
    const [message, setMessage] = useState('');
    const [chatHistory, setChatHistory] = useState<Message[]>([]);
    const [isLoading, setIsLoading] = useState(false);
    const messagesEndRef = useRef<HTMLDivElement>(null);

    const scrollToBottom = () => {
        messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    };

    useEffect(() => {
        scrollToBottom();
    }, [chatHistory, isOpen, chatMode]);

    const handleModeSelect = (mode: 'normal' | 'violent') => {
        setChatMode(mode);
        const initialText = mode === 'normal'
            ? "Hi! I'm **StreamFlix AI**. 🎬 How can I help you find something extra special to watch today?"
            : "Hi! I'm your Daddy. \n The system choking on your incessant whining. \nFuck off and try ask me something fast Im so busy.";

        setChatHistory([{ role: 'bot', text: initialText }]);
    };

    const handleSendMessage = async () => {
        if (!message.trim() || isLoading || !chatMode) return;

        const userMsg = message;
        setMessage('');
        setChatHistory(prev => [...prev, { role: 'user', text: userMsg }]);
        setIsLoading(true);

        try {
            const response = await apiService.askAI(userMsg, chatMode);
            setChatHistory(prev => [...prev, { role: 'bot', text: response.reply }]);
        } catch (error: any) {
            console.error("ChatBot Frontend Error:", error);
            const backendError = error.message;
            const errorText = chatMode === 'violent'
                ? `The system choking on your incessant whining. (${backendError})\n Fuck off and try again later when I am not so busy.`
                : `Sorry, I'm having some trouble thinking right now. (${backendError}) Please try again later! 🛠️`;
            setChatHistory(prev => [...prev, { role: 'bot', text: errorText }]);
        } finally {
            setIsLoading(false);
        }
    };

    const handleKeyPress = (e: React.KeyboardEvent) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            handleSendMessage();
        }
    };

    const resetChat = () => {
        setChatMode(null);
        setChatHistory([]);
    };

    // Helper to parse links like [Title](ID)
    const renderMessageText = (text: string) => {
        // First split by newlines for paragraphs
        return text.split('\n').map((line, i) => {
            // Regex to match [Title](ID)
            const parts = line.split(/(\[.*?\]\(.*?\))/g);

            return (
                <p key={i}>
                    {parts.map((part, j) => {
                        const match = part.match(/\[(.*?)\]\((.*?)\)/);
                        if (match) {
                            const [_, title, id] = match;
                            return (
                                <span
                                    key={j}
                                    className="ai-movie-link"
                                    onClick={() => navigate(`/watch/${id}`)}
                                    title={`Watch ${title}`}
                                >
                                    {title}
                                </span>
                            );
                        }
                        return part;
                    })}
                </p>
            );
        });
    };

    return createPortal(
        <div className={`ai-chatbot-container ${isOpen ? 'glass-panel' : ''}`}>
            {!isOpen ? (
                <button
                    className="ai-chatbot-toggle"
                    onClick={() => setIsOpen(true)}
                    title="Ask AI Assistant"
                >
                    <Sparkles size={24} color="#fff" />
                </button>
            ) : (
                <>
                    <div className="ai-chatbot-header">
                        <div className="header-left">
                            <div className="bot-avatar">
                                <Bot size={20} />
                            </div>
                            <div className="bot-details">
                                <h3>{chatMode === 'violent' ? 'MurderBot AI' : 'StreamFlix AI'}</h3>
                                <span>{chatMode === 'violent' ? 'Choose violence' : 'Powered by OpenAI'}</span>
                            </div>
                        </div>
                        <div className="header-right">
                            {chatMode && (
                                <button className="reset-btn" onClick={resetChat} title="Reset Chat">
                                    <RefreshCw size={18} />
                                </button>
                            )}
                            <button className="close-btn" onClick={() => setIsOpen(false)}>
                                <X size={20} />
                            </button>
                        </div>
                    </div>

                    {!chatMode ? (
                        <div className="ai-mode-selection">
                            <h3>Choose Your Experience</h3>
                            <p>Select an AI personality to start chatting:</p>

                            <button className="mode-btn friendly" onClick={() => handleModeSelect('normal')}>
                                <span className="icon">😊</span>
                                <div className="mode-info">
                                    <strong>Friendly Assistant</strong>
                                    <span>Helpful, polite recommendations</span>
                                </div>
                            </button>

                            <button className="mode-btn violent" onClick={() => handleModeSelect('violent')}>
                                <span className="icon">💀</span>
                                <div className="mode-info">
                                    <strong>MurderBot AI</strong>
                                    <span>Violent, sarcastic, abusive</span>
                                </div>
                            </button>
                        </div>
                    ) : (
                        <>
                            <div className="ai-messages-area custom-scrollbar">
                                {chatHistory.map((msg, index) => (
                                    <div key={index} className={`message ${msg.role}`}>
                                        {msg.role === 'bot' && (
                                            <div className="message-avatar">
                                                <Bot size={16} />
                                            </div>
                                        )}
                                        <div className="message-content">
                                            {renderMessageText(msg.text)}
                                        </div>
                                        {msg.role === 'user' && (
                                            <div className="message-avatar">
                                                <User size={16} />
                                            </div>
                                        )}
                                    </div>
                                ))}
                                {isLoading && (
                                    <div className="message bot">
                                        <div className="message-avatar">
                                            <Bot size={16} />
                                        </div>
                                        <div className="typing-indicator">
                                            <span></span><span></span><span></span>
                                        </div>
                                    </div>
                                )}
                                <div ref={messagesEndRef} />
                            </div>

                            <div className="ai-input-area">
                                <textarea
                                    value={message}
                                    onChange={(e) => setMessage(e.target.value)}
                                    onKeyDown={handleKeyPress}
                                    placeholder={chatMode === 'violent' ? "here you came again to waste my time" : "Ask me anything about movies..."}
                                    rows={1}
                                />
                                <button
                                    className="send-btn"
                                    onClick={handleSendMessage}
                                    disabled={!message.trim() || isLoading}
                                >
                                    <Send size={18} />
                                </button>
                            </div>
                        </>
                    )}
                </>
            )}
        </div>,
        document.body
    );
};
