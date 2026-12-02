# syntax=docker/dockerfile:1
#

# --- Stage 1: build the SPA -------------------------------------------------
FROM node:22-alpine AS build
LABEL maintainer="Dieter Weber <d.weber@fz-juelich.de>"

WORKDIR /app

# Install dependencies first so this layer is cached unless the lockfile changes.
COPY mgmtinterface-ui/package.json mgmtinterface-ui/package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci

COPY branding/ /branding/

# The UI is served at the root of the mgmt domain, which is what the build
# assumes when VITE_BASE_PATH is not set (see vite.config.ts). The bundle's
# asset URLs and the router basename both follow that one value.

# The version the footer shows: `git describe --tags` of the commit, passed in by
# the image workflows. Left empty, as in a local `docker compose build`, the UI
# shows the version in package.json. Declared only here, so that a new version
# leaves the dependency layer above alone.
ARG VITE_APP_VERSION=""
ENV VITE_APP_VERSION=${VITE_APP_VERSION}

COPY mgmtinterface-ui/ ./
RUN npm run build

# --- Stage 2: serve the static bundle with nginx ----------------------------
FROM nginx:alpine
LABEL maintainer="Dieter Weber <d.weber@fz-juelich.de>"

# Serve the bundle from the root, where its asset URLs were built for, so a
# request for /assets/<hash>.js resolves to a real file on disk. The mgmt-domain
# proxy (mgmtinterface-proxy) forwards here every path it has no other place
# for; the legacy Flask UI has /old/.
COPY --from=build /app/dist /usr/share/nginx/html
COPY mgmtinterface-ui/nginx.conf /etc/nginx/conf.d/default.conf
