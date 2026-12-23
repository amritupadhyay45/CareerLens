# syntax=docker/dockerfile:1

# ---- build the static bundle ----
FROM node:26-alpine AS build
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .
# The API address is compiled into the bundle, so it is a build argument.
ARG VITE_API_URL=http://localhost:8000
ENV VITE_API_URL=$VITE_API_URL
RUN npm run build

# ---- serve it with nginx ----
FROM nginx:alpine
# Origin the browser may call (used in the Content-Security-Policy connect-src).
# It must match VITE_API_URL's origin. The base image renders /etc/nginx/templates/*.template
# with envsubst at container start.
ENV API_ORIGIN=http://localhost:8000
COPY nginx/default.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD ["wget", "-q", "-O", "/dev/null", "http://127.0.0.1/healthz"]
