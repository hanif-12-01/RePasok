# Citra Next.js — RePasok Web. Tahap terakhir (`prod`) adalah bawaan `docker build`.

FROM node:22-alpine AS base
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1

FROM base AS deps
COPY package.json package-lock.json ./
RUN npm ci

# Pengembangan (dipakai compose.yaml).
FROM deps AS dev
COPY . .
EXPOSE 3000
CMD ["npm", "run", "dev"]

FROM deps AS build
# Alamat API dibaca SAAT BUILD: rewrite `/api/*` dibekukan ke dalam hasil build.
ARG API_INTERNAL_URL=http://api:8000
ENV API_INTERNAL_URL=$API_INTERNAL_URL NEXT_OUTPUT=standalone
COPY . .
RUN npm run build

# Server: hanya keluaran `standalone`, berjalan sebagai pengguna biasa.
FROM base AS prod
ENV NODE_ENV=production HOSTNAME=0.0.0.0 PORT=3000
COPY --from=build /app/.next/standalone ./
COPY --from=build /app/.next/static ./.next/static
COPY --from=build /app/public ./public
USER node
EXPOSE 3000
CMD ["node", "server.js"]
