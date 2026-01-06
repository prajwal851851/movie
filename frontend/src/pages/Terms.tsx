import React from 'react';

export const Terms: React.FC = () => {
    return (
        <div className="min-h-screen bg-dark-900">
            {/* Header */}
            <div className="bg-gradient-to-r from-purple-900/20 to-pink-900/20 border-b border-white/10 py-16">
                <div className="max-w-4xl mx-auto px-6 md:px-12">
                    <h1 className="text-4xl md:text-5xl font-black text-white mb-4">
                        Terms and Conditions
                    </h1>
                    <p className="text-gray-400 text-lg">
                        Please read these terms carefully before using StreamMux
                    </p>
                </div>
            </div>

            {/* Terms Content */}
            <div className="max-w-4xl mx-auto px-6 md:px-12 py-12">
                <div className="prose prose-invert max-w-none">
                    <div className="bg-dark-800/40 backdrop-blur-md rounded-xl border border-white/5 p-8 space-y-8">
                        {/* Introduction */}
                        <section>
                            <p className="text-gray-300 leading-relaxed">
                                This Agreement contains the complete terms and conditions that apply to your participation in our site. If you wish to use the site including its tools and services please read these terms of use carefully. By accessing this site or using any part of the site or any content or services hereof, you agree to become bound by these terms and conditions. If you do not agree to all the terms and conditions, then you may not access the site or use the content or any services in the site.
                            </p>
                        </section>

                        {/* Modifications */}
                        <section>
                            <h2 className="text-2xl font-bold text-white mb-4">
                                Modifications of Terms and Conditions
                            </h2>
                            <p className="text-gray-300 leading-relaxed">
                                Amendments to this agreement can be made and effected by us from time to time without specific notice to your end. Agreement posted on the Site reflects the latest agreement and you should carefully review the same before you use our site.
                            </p>
                        </section>

                        {/* Use of Site */}
                        <section>
                            <h2 className="text-2xl font-bold text-white mb-4">
                                Use of the Site
                            </h2>
                            <p className="text-gray-300 leading-relaxed mb-4">
                                The Site allows you to stream movies and TV shows online. However, you are prohibited to do the following acts:
                            </p>
                            <ul className="list-disc list-inside space-y-2 text-gray-300 ml-4">
                                <li>Use our sites, including its services and or tools if you are not able to form legally binding contracts, are under the age of 18, or are temporarily or indefinitely suspended from using our sites, services, or tools</li>
                                <li>Collecting information about users' personal information</li>
                                <li>Post false, inaccurate, misleading, defamatory, or libelous content</li>
                                <li>Transmit any worms or viruses or any code of a destructive nature</li>
                                <li>Attempt to gain unauthorized access to the site or its systems</li>
                                <li>Use the site for any illegal or unauthorized purpose</li>
                            </ul>
                        </section>

                        {/* User Conduct */}
                        <section>
                            <h2 className="text-2xl font-bold text-white mb-4">
                                User Conduct
                            </h2>
                            <p className="text-gray-300 leading-relaxed">
                                You must qualify that you are 18 years or older to use this site. You must not transmit any worms or viruses or any code of a destructive nature. Any information provided by you or gathered by the site or third parties during any visit to the site shall be subject to StreamMux's Privacy Policy.
                            </p>
                        </section>

                        {/* Content Disclaimer */}
                        <section>
                            <h2 className="text-2xl font-bold text-white mb-4">
                                Content Disclaimer
                            </h2>
                            <p className="text-gray-300 leading-relaxed">
                                StreamMux does not store any files on our server. We only link to media which is hosted on 3rd party services. All content is provided by non-affiliated third parties. We have no control over the content of these sites.
                            </p>
                        </section>

                        {/* Limitation of Liability */}
                        <section>
                            <h2 className="text-2xl font-bold text-white mb-4">
                                Limitation of Liability
                            </h2>
                            <p className="text-gray-300 leading-relaxed">
                                StreamMux shall not be liable for any direct, indirect, incidental, special, consequential or exemplary damages resulting from your use of the site. This includes but is not limited to damages for loss of profits, goodwill, use, data or other intangible losses.
                            </p>
                        </section>

                        {/* Privacy */}
                        <section>
                            <h2 className="text-2xl font-bold text-white mb-4">
                                Privacy
                            </h2>
                            <p className="text-gray-300 leading-relaxed">
                                We respect your privacy. StreamMux does not require registration or collect personal information. We do not share any user data with third parties. Your use of the site is completely anonymous.
                            </p>
                        </section>

                        {/* Contact */}
                        <section className="pt-4 border-t border-white/10">
                            <p className="text-gray-400 text-sm">
                                Last updated: {new Date().toLocaleDateString('en-US', { year: 'numeric', month: 'long', day: 'numeric' })}
                            </p>
                            <p className="text-gray-400 text-sm mt-2">
                                If you have any questions about these Terms, please contact us.
                            </p>
                        </section>
                    </div>
                </div>
            </div>
        </div>
    );
};
