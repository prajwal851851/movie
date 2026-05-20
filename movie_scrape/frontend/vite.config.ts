import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
    plugins: [react()],
    server: {
        host: true,
        port: 5173,
        proxy: {
            '/api': {
                target: 'http://localhost:8001',
                changeOrigin: true,
            },
            '/player': {
                target: 'http://localhost:8001',
                changeOrigin: true,
            },
            '/ws': {
                target: 'ws://localhost:8001',
                ws: true,
                changeOrigin: true,
            },
        },
    },
    build: {
        outDir: 'dist',
        assetsDir: 'assets',
        emptyOutDir: true,

        // PERFORMANCE: Code splitting and optimization
        rollupOptions: {
            output: {
                manualChunks: {
                    // Separate vendor code for better caching
                    'react-vendor': ['react', 'react-dom', 'react-router-dom'],
                    'ui-vendor': ['lucide-react', 'react-helmet-async'],
                    'video-vendor': ['hls.js'],
                },
            },
        },

        // Aggressive minification for smaller bundles
        minify: 'terser',
        terserOptions: {
            compress: {
                drop_console: true, // Remove console.logs in production
                drop_debugger: true,
                pure_funcs: ['console.log', 'console.info'], // Remove these functions
            },
        },

        // Warn if chunks exceed size limits
        chunkSizeWarningLimit: 500, // 500KB warning threshold

        // Enable source maps only for errors (smaller bundles)
        sourcemap: false,
    },
})
