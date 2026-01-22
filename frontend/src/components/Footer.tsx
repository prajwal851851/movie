import React from 'react';
import { Link } from 'react-router-dom';
import { AdBanner } from './AdBanner';

export const Footer: React.FC = () => {
    return (
        <footer className="bg-gradient-to-b from-dark-900 to-black border-t border-white/10 mt-20">
            <div className="max-w-7xl mx-auto px-6 md:px-12 py-12">
                {/* Main Footer Content */}
                <div className="grid grid-cols-1 md:grid-cols-3 gap-8 mb-8">
                    {/* Brand Section */}
                    <div className="space-y-4">
                        <div className="flex items-center gap-3">
                            <div className="w-10 h-10 bg-gradient-to-br from-purple-500 to-pink-500 rounded-lg flex items-center justify-center">
                                <span className="text-white font-black text-xl">S</span>
                            </div>
                            <h3 className="text-2xl font-black text-white">StreamMux</h3>
                        </div>
                        <p className="text-gray-400 text-sm leading-relaxed">
                            StreamMux is a premium movies streaming site. We let you watch over 200k movies and TV-Series with advanced features like Watch Parties and personalized Watchlists.
                        </p>
                        <p className="text-xs text-gray-500 italic">
                            StreamMux does not store any files on our server, we only linked to the media which is hosted on 3rd party services.
                        </p>
                    </div>

                    {/* Quick Links */}
                    <div className="space-y-4">
                        <h4 className="text-lg font-bold text-white uppercase tracking-wider">Quick Links</h4>
                        <nav className="flex flex-col space-y-2">
                            <Link to="/" className="text-gray-400 hover:text-purple-400 transition-colors text-sm">
                                Home
                            </Link>
                            <Link to="/movies" className="text-gray-400 hover:text-purple-400 transition-colors text-sm">
                                Movies
                            </Link>
                            <Link to="/tv-shows" className="text-gray-400 hover:text-purple-400 transition-colors text-sm">
                                TV Shows
                            </Link>
                            <Link to="/trending" className="text-gray-400 hover:text-purple-400 transition-colors text-sm">
                                Trending
                            </Link>
                            <Link to="/kids" className="text-gray-400 hover:text-purple-400 transition-colors text-sm">
                                Kids
                            </Link>
                        </nav>
                    </div>

                    {/* Support & Info */}
                    <div className="space-y-4">
                        <h4 className="text-lg font-bold text-white uppercase tracking-wider">Support & Info</h4>
                        <nav className="flex flex-col space-y-2">
                            <Link to="/faq" className="text-gray-400 hover:text-purple-400 transition-colors text-sm">
                                FAQ
                            </Link>
                            <Link to="/terms" className="text-gray-400 hover:text-purple-400 transition-colors text-sm">
                                Terms of Service
                            </Link>
                            <Link to="/contact" className="text-gray-400 hover:text-purple-400 transition-colors text-sm">
                                Contact Us
                            </Link>
                            <Link to="/privacy" className="text-gray-400 hover:text-purple-400 transition-colors text-sm">
                                Privacy Policy
                            </Link>
                            <div className="flex items-center gap-2 text-sm">
                                <span className="text-gray-400">Android App</span>
                                <span className="px-2 py-1 bg-purple-500/20 text-purple-400 rounded text-xs font-semibold">
                                    Coming Soon
                                </span>
                            </div>
                        </nav>
                    </div>
                </div>

                {/* Footer Ad Banner */}
                <div className="pt-8 mb-8 border-t border-white/5 flex flex-col items-center">
                    <div className="text-[10px] text-dark-500 uppercase tracking-widest mb-4 font-bold">Recommended</div>
                    <AdBanner spot="76dd0e57bb1142a28b4018d6f819315a" width="728" height="90" className="hidden md:flex" />
                    <AdBanner spot="76dd0e57bb1142a28b4018d6f819315a" width="300" height="250" className="flex md:hidden" />
                </div>

                {/* Bottom Bar */}
                <div className="pt-8 border-t border-white/5">
                    <div className="flex flex-col md:flex-row justify-between items-center gap-4">
                        <p className="text-gray-500 text-sm">
                            © {new Date().getFullYear()} StreamMux. All rights reserved.
                        </p>
                        <p className="text-gray-600 text-xs">
                            Made with ❤️ for movie lovers worldwide
                        </p>
                    </div>
                </div>
            </div>
        </footer>
    );
};
