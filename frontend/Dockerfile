# syntax=docker/dockerfile:1
# ---------------------------------------------------------------------------
# Stage 1: build the React app with Vite.
# ---------------------------------------------------------------------------
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
# Inside Docker the real backend is there, so turn the in-browser mock off.
ARG VITE_USE_MOCKS=false
ENV VITE_USE_MOCKS=$VITE_USE_MOCKS
RUN npm run build

# ---------------------------------------------------------------------------
# Stage 2: serve the static files with nginx and proxy /api to the backend.
# ---------------------------------------------------------------------------
FROM nginx:1.31-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
HEALTHCHECK --interval=10s --timeout=3s --retries=5 CMD wget -qO- http://127.0.0.1/healthz || exit 1
