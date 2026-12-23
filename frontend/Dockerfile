FROM node:20-alpine AS builder

WORKDIR /build
ENV NODE_OPTIONS="--dns-result-order=ipv4first"
COPY package.json ./
RUN npm install --omit=dev --no-audit --no-fund --loglevel=info
COPY index.html vite.config.js eslint.config.js ./
COPY src ./src
RUN npm run build

FROM nginxinc/nginx-unprivileged:1.27-alpine AS runtime

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /build/dist /usr/share/nginx/html

EXPOSE 8080

HEALTHCHECK --interval=15s --timeout=5s --start-period=5s --retries=3 \
    CMD ["wget", "-qO-", "http://127.0.0.1:8080/nginx-health"]
