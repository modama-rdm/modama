import {readFileSync} from 'node:fs'
import {defineConfig, loadEnv} from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// The version in the footer says what the bundle was built from. The image build
// passes it in as VITE_APP_VERSION: the output of `git describe --tags`, which is
// the release tag on a release build (v0.10.0) and e.g. v0.10.0-3-gabc1234 on a
// build in between. Without it, as in local dev and in the tests, it is the
// version in package.json, which a release sets to its own. Either way it is
// injected as the `__APP_VERSION__` global (see `define` below), without the
// leading "v": the footer writes that itself.
const pkg = JSON.parse(readFileSync('./package.json', 'utf-8')) as {version: string}

// https://vite.dev/config/
export default defineConfig(({mode}) => {
    const env = loadEnv(mode, process.cwd(), '')

    // The backend can't run on macOS (Linux-only stack), so for local dev we
    // proxy the API to the test server — e.g. the UTM Debian VM running the test
    // stack. Set VITE_API_PROXY to that VM's address (default: the test stack's
    // mapped port). Never point this at production.
    const apiTarget = env.VITE_API_PROXY || 'http://localhost:5001'

    const version = (env.VITE_APP_VERSION ?? '').trim().replace(/^v/, '') || pkg.version

    // Only the JSON API is proxied to the backend: /mgmt-api, the FastAPI
    // service. The SPA owns its own /login, /logout, etc. as client routes —
    // proxying those would send the browser to the legacy Flask login page
    // instead of this app.
    const proxy = {
        '/mgmt-api': {target: apiTarget, changeOrigin: true},
    }

    // Public base path the app is served from: the root ('/'), in production
    // (the legacy Flask UI has /old/) as in local dev at http://localhost:5180/.
    // Set VITE_BASE_PATH to build for a sub-path. The router reads this same
    // value back via import.meta.env.BASE_URL for its basename — keep them in
    // sync by never hardcoding the path anywhere else.
    const base = env.VITE_BASE_PATH || '/'

    // Serve static assets (logos, favicon) straight from the repo's shared
    // top-level branding/ folder instead of keeping a duplicate copy in the app.
    // Vite publishes everything here at the base root, so `branding/modama.svg`
    // is referenced as `${BASE_URL}modama.svg`. The Docker build makes this path
    // resolve by building from the repo root (see Dockerfile).
    const publicDir = '../branding'

    return {
        base,
        publicDir,
        define: {__APP_VERSION__: JSON.stringify(version)},
        plugins: [react(), tailwindcss()],
        server: {port: 5180, proxy},
        test: {
            environment: 'jsdom',
            clearMocks: true,
            unstubGlobals: true,
            setupFiles: ['./src/test/setup.ts'],
        },
    }
})
