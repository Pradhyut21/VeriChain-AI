FROM node:22-bookworm-slim AS builder
WORKDIR /code
COPY apps/web/package*.json ./
RUN npm ci --no-audit --no-fund
COPY apps/web/ ./
ARG API_INTERNAL_URL=http://intelligence:8000
ENV API_INTERNAL_URL=$API_INTERNAL_URL NEXT_TELEMETRY_DISABLED=1
RUN npm run build

FROM node:22-bookworm-slim
WORKDIR /app
ENV NODE_ENV=production HOSTNAME=0.0.0.0 NEXT_TELEMETRY_DISABLED=1 PORT=3000
COPY --from=builder --chown=node:node /code/.next/standalone ./
COPY --from=builder --chown=node:node /code/.next/static ./.next/static
USER node
EXPOSE 3000
CMD ["node","server.js"]
