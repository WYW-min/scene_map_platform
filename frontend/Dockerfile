FROM node:22-alpine AS build

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY index.html tsconfig.json tsconfig.app.json tsconfig.node.json vite.config.ts ./
COPY config ./config
COPY src ./src
RUN npm run build

FROM nginx:1.27-alpine

ENV FRONTEND_STATIC_SERVER_PORT=8080

COPY static-server/default.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 8080
