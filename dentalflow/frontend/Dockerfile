FROM node:20-alpine AS base
WORKDIR /app

# NEXT_PUBLIC_* values must be available during `next build` so they get inlined
# into the client bundle.
ARG NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
ARG NEXT_PUBLIC_AGENT_INGEST_URL=
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL
ENV NEXT_PUBLIC_AGENT_INGEST_URL=$NEXT_PUBLIC_AGENT_INGEST_URL

COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build
EXPOSE 3000
ENV NODE_ENV=production
RUN apk add --no-cache curl
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD curl -fsS http://127.0.0.1:3000/ || exit 1
CMD ["npm", "start"]
