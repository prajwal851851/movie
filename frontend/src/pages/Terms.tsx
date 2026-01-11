import React from 'react';

export const Terms: React.FC = () => {
    return (
        <div className="min-h-screen bg-dark-900">
            {/* Header */}
            <div className="bg-gradient-to-r from-red-900/20 to-primary/20 border-b border-white/10 py-16">
                <div className="max-w-4xl mx-auto px-6 md:px-12">
                    <h1 className="text-4xl md:text-5xl font-black text-white mb-4">
                        Terms of Service
                    </h1>
                    <p className="text-gray-400 text-lg">
                        Agreement for using the StreamMux platform
                    </p>
                </div>
            </div>

            {/* Terms Content */}
            <div className="max-w-4xl mx-auto px-6 md:px-12 py-12">
                <div className="prose prose-invert max-w-none">
                    <div className="bg-dark-800/40 backdrop-blur-md rounded-xl border border-white/5 p-8 space-y-8">
                        {/* Introduction */}
                        <section>
                            <h2 className="text-2xl font-bold text-white mb-4">1. Acceptance of Terms</h2>
                            <p className="text-gray-300 leading-relaxed">
                                By accessing and using StreamMux, you agree to be bound by these Terms of Service. If you do not agree to these terms, please do not use our service. These terms apply to all visitors, users, and others who access the platform.
                            </p>
                        </section>

                        {/* Use of Site */}
                        <section>
                            <h2 className="text-2xl font-bold text-white mb-4">2. User Accounts</h2>
                            <p className="text-gray-300 leading-relaxed mb-4">
                                To access certain features like "My List" and "Favorites", you must create an account. You are responsible for:
                            </p>
                            <ul className="list-disc list-inside space-y-2 text-gray-300 ml-4">
                                <li>Maintaining the confidentiality of your account password</li>
                                <li>Providing an accurate and valid email address</li>
                                <li>All activities that occur under your account</li>
                            </ul>
                        </section>

                        {/* Content Policy */}
                        <section>
                            <h2 className="text-2xl font-bold text-white mb-4">3. Content Disclaimer</h2>
                            <p className="text-gray-300 leading-relaxed">
                                StreamMux is a search engine and directory for media. We do not host, store, or upload any videos on our own servers. All content provided is hosted by non-affiliated third-party providers. We are not responsible for the accuracy, compliance, copyright, legality, or decency of the content found on those third-party sites.
                            </p>
                        </section>

                        {/* Prohibited Acts */}
                        <section>
                            <h2 className="text-2xl font-bold text-white mb-4">4. Prohibited Uses</h2>
                            <p className="text-gray-300 leading-relaxed mb-4">
                                You agree not to:
                            </p>
                            <ul className="list-disc list-inside space-y-2 text-gray-300 ml-4">
                                <li>Use the service for any illegal purpose</li>
                                <li>Attempt to scrape, crawl, or bypass site protections</li>
                                <li>Post malicious code, viruses, or spam</li>
                                <li>Abuse the "Watch Party" or "Chat" features to harass others</li>
                            </ul>
                        </section>

                        {/* Termination */}
                        <section>
                            <h2 className="text-2xl font-bold text-white mb-4">5. Termination</h2>
                            <p className="text-gray-300 leading-relaxed">
                                We reserve the right to terminate or suspend your account immediately, without prior notice or liability, for any reason whatsoever, including without limitation if you breach the Terms.
                            </p>
                        </section>

                        {/* Limitation of Liability */}
                        <section>
                            <h2 className="text-2xl font-bold text-white mb-4">6. Limitation of Liability</h2>
                            <p className="text-gray-300 leading-relaxed">
                                In no event shall StreamMux be liable for any indirect, incidental, special, consequential or punitive damages, including without limitation, loss of profits, data, use, or other intangible losses.
                            </p>
                        </section>

                        {/* Contact */}
                        <section className="pt-4 border-t border-white/10">
                            <p className="text-gray-400 text-sm">
                                Last updated: {new Date().toLocaleDateString('en-US', { year: 'numeric', month: 'long', day: 'numeric' })}
                            </p>
                            <p className="text-gray-400 text-sm mt-2">
                                If you have any questions about these Terms, please reach out via our contact page.
                            </p>
                        </section>
                    </div>
                </div>
            </div>
        </div>
    );
};
