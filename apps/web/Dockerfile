# MAGO web: Next.js standalone server, one public origin. The browser calls
# relative /api/*; this server proxies to FastAPI using the server-only
# MAGO_API_INTERNAL_URL at request runtime, so no API URL is baked in here
# and the image builds with no secrets and no provider key.
# Sized for Railway Free (0.5 GB RAM, 1 vCPU): standalone output, telemetry
# off (periodic outbound calls would also stop the service sleeping), and a
# 384 MB old-space cap leaving room for Node/OS overhead inside 512 MB.
FROM node:20-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM node:20-alpine AS builder
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1
COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN npm run build

FROM node:20-alpine AS runner
WORKDIR /app
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    NODE_OPTIONS=--max-old-space-size=384 \
    PORT=3000 \
    HOSTNAME=0.0.0.0
RUN addgroup --system --gid 1001 nodejs \
 && adduser --system --uid 1001 nextjs
COPY --from=builder --chown=nextjs:nodejs /app/.next/standalone ./
COPY --from=builder --chown=nextjs:nodejs /app/.next/static ./.next/static
COPY --from=builder --chown=nextjs:nodejs /app/public ./public
USER nextjs
EXPOSE 3000
# Standalone server.js honours $PORT (Railway injects it) and $HOSTNAME.
CMD ["node", "server.js"]
