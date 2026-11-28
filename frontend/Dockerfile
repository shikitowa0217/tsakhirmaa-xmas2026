# Next.js frontend (standalone)
FROM node:22-slim AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM node:22-slim AS build
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1 \
    # next.config rewrites (/xmas2026/api → backend) — production-д nginx шууд backend руу чиглүүлдэг.
    BACKEND_URL=http://backend:8000
COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN npm run build \
    && cp -r public .next/standalone/ \
    && cp -r .next/static .next/standalone/.next/

FROM node:22-slim AS runner
WORKDIR /app
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3000 \
    HOSTNAME=0.0.0.0 \
    # Server component-ууд өдөрлөгийн мэдээллийг Django-оос шууд уншина (lib/eventServer.ts).
    BACKEND_URL=http://backend:8000
COPY --from=build --chown=node:node /app/.next/standalone ./
USER node
EXPOSE 3000
CMD ["node", "server.js"]
