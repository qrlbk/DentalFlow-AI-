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
CMD ["npm", "start"]
