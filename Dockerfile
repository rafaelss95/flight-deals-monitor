FROM node:22-bookworm

WORKDIR /app

ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
ENV NODE_OPTIONS=--disable-warning=ExperimentalWarning

COPY package.json package-lock.json ./
RUN npm ci

COPY tsconfig.json tsconfig.build.json eslint.config.js ./
COPY src ./src
COPY config ./config

RUN npm run build \
  && npx playwright install --with-deps chromium \
  && npm prune --omit=dev \
  && rm -rf /var/lib/apt/lists/*

RUN mkdir -p /app/data

VOLUME ["/app/data"]

CMD ["node", "--disable-warning=ExperimentalWarning", "dist/main.js"]
