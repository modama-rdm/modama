/**
 * Build-time constants injected by Vite's `define` (see vite.config.ts).
 * `__APP_VERSION__` is replaced at build time with the version the bundle was
 * built from: the release tag of an image build (`git describe --tags`, without
 * the leading "v"), or the `package.json` version where none is passed in, as in
 * local dev and in the tests. It costs nothing at runtime.
 */
declare const __APP_VERSION__: string
