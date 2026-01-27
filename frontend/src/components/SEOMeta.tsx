import React from 'react';
import { Helmet } from 'react-helmet-async';

interface SEOMetaProps {
    title?: string;
    description?: string;
    keywords?: string;
    ogTitle?: string;
    ogDescription?: string;
    ogImage?: string;
    canonicalUrl?: string;
    type?: string;
    schema?: string;
}

export const SEOMeta: React.FC<SEOMetaProps> = ({
    title,
    description,
    keywords,
    ogTitle,
    ogDescription,
    ogImage = 'https://streammux.digital/og-image.jpg',
    canonicalUrl,
    type = 'website',
    schema
}) => {
    const siteTitle = 'StreamMux';
    const fullTitle = title ? `${title} | ${siteTitle}` : siteTitle;
    const isWatchPage = window.location.pathname.startsWith('/watch/');

    // SEO OPTIMIZATION: Tier 1 targeting with location keywords and trust signals
    const defaultDescription = 'Watch movies and TV shows online free in HD - USA, UK, Canada. Safe streaming, no signup, no credit card. 200k+ titles available 2026.';

    // Add unique prefix for movie/tv detail pages to improve indexing uniqueness
    let finalDescription = description || defaultDescription;
    if (isWatchPage && title) {
        // Add "USA" to improve US search visibility
        const uniquePrefix = `Watch ${title} online free in HD quality - USA, UK, CA. Stream instantly, no registration. `;
        finalDescription = uniquePrefix + finalDescription;
    }
    const finalCanonical = canonicalUrl || window.location.href;

    return (
        <Helmet>
            {/* Standard meta tags */}
            <title>{fullTitle}</title>
            <meta name="description" content={finalDescription} />
            {keywords && <meta name="keywords" content={keywords} />}
            <link rel="canonical" href={finalCanonical} />

            {/* Open Graph / Facebook */}
            <meta property="og:type" content={type} />
            <meta property="og:title" content={ogTitle || fullTitle} />
            <meta property="og:description" content={ogDescription || finalDescription} />
            <meta property="og:image" content={ogImage} />
            <meta property="og:url" content={finalCanonical} />

            {/* Twitter */}
            <meta name="twitter:card" content="summary_large_image" />
            <meta name="twitter:title" content={ogTitle || fullTitle} />
            <meta name="twitter:description" content={ogDescription || finalDescription} />
            <meta name="twitter:image" content={ogImage} />

            {schema && (
                <script type="application/ld+json">
                    {schema}
                </script>
            )}
        </Helmet>
    );
};
