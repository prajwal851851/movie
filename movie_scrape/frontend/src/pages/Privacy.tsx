import React from 'react';

export const Privacy: React.FC = () => {
    return (
        <div className="min-h-screen bg-dark-900">
            {/* Header */}
            <div className="bg-gradient-to-r from-blue-900/20 to-purple-900/20 border-b border-white/10 py-16">
                <div className="max-w-4xl mx-auto px-6 md:px-12">
                    <h1 className="text-4xl md:text-5xl font-black text-white mb-4">
                        Privacy Policy
                    </h1>
                    <p className="text-gray-400 text-lg">
                        Your privacy is important to us. Learn how we protect your data.
                    </p>
                </div>
            </div>

            {/* Content */}
            <div className="max-w-4xl mx-auto px-6 md:px-12 py-12">
                <div className="prose prose-invert max-w-none">
                    <div className="bg-dark-800/40 backdrop-blur-md rounded-xl border border-white/5 p-8 space-y-8">
                        <section>
                            <h2 className="text-2xl font-bold text-white mb-4">1. Information We Collect</h2>
                            <p className="text-gray-300 leading-relaxed">
                                At StreamMux, we collect minimal information necessary to provide our services:
                            </p>
                            <ul className="list-disc list-inside space-y-2 text-gray-300 ml-4 mt-4">
                                <li><strong>Account Information:</strong> When you register, we collect your email address to provide access to your watchlist and account features.</li>
                                <li><strong>Usage Data:</strong> We may collect data on how you interact with our site to improve user experience.</li>
                                <li><strong>Cookies:</strong> We use essential cookies to keep you logged in and remember your preferences.</li>
                            </ul>
                        </section>

                        <section>
                            <h2 className="text-2xl font-bold text-white mb-4">2. How We Use Your Information</h2>
                            <p className="text-gray-300 leading-relaxed">
                                We use your info to:
                            </p>
                            <ul className="list-disc list-inside space-y-2 text-gray-300 ml-4 mt-4">
                                <li>Send verification OTPs and password reset emails.</li>
                                <li>Personalize your experience (favorites, watch history).</li>
                                <li>Monitor and protect the security of our services.</li>
                            </ul>
                        </section>

                        <section>
                            <h2 className="text-2xl font-bold text-white mb-4">3. Data Security</h2>
                            <p className="text-gray-300 leading-relaxed">
                                We implement industry-standard security measures to protect your personal information. However, please note that no method of transmission over the internet is 100% secure.
                            </p>
                        </section>

                        <section>
                            <h2 className="text-2xl font-bold text-white mb-4">4. Third-Party Links</h2>
                            <p className="text-gray-300 leading-relaxed">
                                Our site contains links to third-party streaming sources. We do not control these websites and are not responsible for their privacy practices. We encourage you to read the privacy policy of every website you visit.
                            </p>
                        </section>

                        <section>
                            <h2 className="text-2xl font-bold text-white mb-4">5. Children's Privacy</h2>
                            <p className="text-gray-300 leading-relaxed">
                                StreamMux is not intended for children under 13. We do not knowingly collect personal information from children.
                            </p>
                        </section>

                        <section className="pt-4 border-t border-white/10">
                            <p className="text-gray-400 text-sm">
                                Last updated: {new Date().toLocaleDateString('en-US', { year: 'numeric', month: 'long', day: 'numeric' })}
                            </p>
                            <p className="text-gray-400 text-sm mt-2">
                                For any privacy-related concerns, please contact our support team.
                            </p>
                        </section>
                    </div>
                </div>
            </div>
        </div>
    );
};
