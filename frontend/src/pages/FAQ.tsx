import React, { useState } from 'react';

interface FAQItem {
    question: string;
    answer: string;
}

const faqData: FAQItem[] = [
    {
        question: "What is StreamMux?",
        answer: "StreamMux is one of the most visited sites for free movie streaming. Unlike other free movie sites, StreamMux does not only provide top-notch content and features but also complete safety. This free site allows users to watch and download tens of thousands of movies and TV shows in HD quality with no ads. StreamMux owns one of the biggest content libraries and premium features that normally cost you ten bucks a month elsewhere. You can find here almost every title of interest, be it the latest release, a classic, a worldwide famous blockbuster or an underrated indie."
    },
    {
        question: "Is StreamMux Safe?",
        answer: "Yes, StreamMux is completely safe. As the site does not have any ads, pop-ups, or commercials, hackers have no chance to install viruses and malware into your device. StreamMux does not require any registration or signup; therefore, you can rest assured your private information such as email address, credit card details are not prone to be leaked. We prioritize your safety and satisfaction above all else."
    },
    {
        question: "Will I Get StreamMux Virus If I Use The Website?",
        answer: "No, StreamMux is absolutely virus-free. As the site does not have any ads, pop-ups, or commercials, hackers have no chance to install viruses and malware into your device. You can enjoy a completely safe and seamless watching experience."
    },
    {
        question: "Is It Legal to Use StreamMux?",
        answer: "Although StreamMux is considered a piracy site, you will not get into any trouble when streaming movies and TV shows online on the site. According to copyright attorneys, only illegal downloading and file sharing might cause criminal or civil charges. Therefore, if you only watch movies online for free, it should not be a big deal. However, if you need to download videos to watch offline later, you should take precautionary measures and proceed at your own risk. The best way to avoid legal issues is to stay anonymous with a reliable VPN."
    },
    {
        question: "How To Download From StreamMux?",
        answer: "Before downloading a video from StreamMux, you should be aware of possible legal issues stated above. If for some reason you need to download the content, don't forget to turn on a VPN. Downloading a video on StreamMux is as easy as streaming it online. All you need to do is to search for the title of interest, go to its sub-page, look for the Download button on the player and click on it."
    },
    {
        question: "Why Should You Watch TV Shows and Movies Online for Free on StreamMux?",
        answer: "Because everyone deserves to watch their favorite movies and TV shows freely, safely, and smoothly. StreamMux offers: an extensive content library with tens of thousands of titles, HD resolution (720p) for free users, seamless streaming with fast loading speed, daily database updates, friendly user interface, mobile-friendly and Chromecast support, zero ads for a safe experience, no account or registration needed, and 24/7 customer service."
    },
    {
        question: "What Happened To StreamMux?",
        answer: "Under extreme pressure from the movie industry, StreamMux may face temporary shutdowns. Free sites come and go, but sites that get massive support from the community always find a way to come back. If one day you cannot access StreamMux anymore, please be patient and wait for our reunion. We always find a way back for our community."
    },
    {
        question: "Why Is StreamMux Not Working?",
        answer: "If StreamMux is not working in your region, it could be due to regional restrictions or temporary server issues. You can check the site status using uptime monitoring tools. For the latest updates, follow our social media accounts on Discord, Facebook, Twitter, and Pinterest. We also recommend trying a VPN if the site is blocked in your region."
    }
];

export const FAQ: React.FC = () => {
    const [openIndex, setOpenIndex] = useState<number | null>(null);

    const toggleFAQ = (index: number) => {
        setOpenIndex(openIndex === index ? null : index);
    };

    return (
        <div className="min-h-screen bg-dark-900">
            {/* Header */}
            <div className="bg-gradient-to-r from-purple-900/20 to-pink-900/20 border-b border-white/10 py-16">
                <div className="max-w-4xl mx-auto px-6 md:px-12">
                    <h1 className="text-4xl md:text-5xl font-black text-white mb-4">
                        Frequently Asked Questions
                    </h1>
                    <p className="text-gray-400 text-lg">
                        Everything you need to know about StreamMux
                    </p>
                </div>
            </div>

            {/* FAQ Content */}
            <div className="max-w-4xl mx-auto px-6 md:px-12 py-12">
                <div className="space-y-4">
                    {faqData.map((faq, index) => (
                        <div
                            key={index}
                            className="bg-dark-800/40 backdrop-blur-md rounded-xl border border-white/5 overflow-hidden transition-all duration-300 hover:border-purple-500/30"
                        >
                            <button
                                onClick={() => toggleFAQ(index)}
                                className="w-full px-6 py-5 flex items-center justify-between text-left transition-colors hover:bg-white/5"
                            >
                                <h3 className="text-lg font-bold text-white pr-4">
                                    {faq.question}
                                </h3>
                                <svg
                                    className={`w-6 h-6 text-purple-400 transition-transform duration-300 flex-shrink-0 ${openIndex === index ? 'rotate-180' : ''
                                        }`}
                                    fill="none"
                                    stroke="currentColor"
                                    viewBox="0 0 24 24"
                                >
                                    <path
                                        strokeLinecap="round"
                                        strokeLinejoin="round"
                                        strokeWidth={2}
                                        d="M19 9l-7 7-7-7"
                                    />
                                </svg>
                            </button>
                            <div
                                className={`transition-all duration-300 ease-in-out ${openIndex === index
                                    ? 'max-h-96 opacity-100'
                                    : 'max-h-0 opacity-0'
                                    }`}
                            >
                                <div className="px-6 pb-5 text-gray-300 leading-relaxed">
                                    {faq.answer}
                                </div>
                            </div>
                        </div>
                    ))}
                </div>
            </div>
        </div>
    );
};
