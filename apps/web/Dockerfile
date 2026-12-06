# Build context: repository root (see docker-compose.yml); paths below start at the root.
FROM node:26.14.0-slim AS build
RUN npm install --global pnpm@12.10.1
WORKDIR /repo

COPY apps/web/package.json apps/web/pnpm-lock.yaml apps/web/pnpm-workspace.yaml apps/web/
RUN cd apps/web && pnpm install --frozen-lockfile

COPY apps/web apps/web
RUN cd apps/web && pnpm ng build platform && pnpm ng build widget

FROM nginx:1.28-alpine
COPY apps/web/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /repo/apps/web/dist/platform/browser /usr/share/nginx/html
# Chat widget for company sites: loader.js, main.js and the font, at /widget/.
COPY --from=build /repo/apps/web/dist/widget/browser /usr/share/nginx/html/widget
EXPOSE 8080
