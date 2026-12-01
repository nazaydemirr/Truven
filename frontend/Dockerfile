FROM node:24-alpine AS build

WORKDIR /app
COPY frontend/package*.json ./
RUN npm ci
COPY frontend ./
ARG VITE_API_ORIGIN=""
ENV VITE_API_ORIGIN=$VITE_API_ORIGIN
RUN npm run build \
    && if [ -n "$VITE_API_ORIGIN" ]; then \
        cp nginx-api-disabled.conf nginx-api-location.conf; \
    else \
        cp nginx-api-proxy.conf nginx-api-location.conf; \
    fi

FROM nginx:1.27-alpine
COPY frontend/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/nginx-api-location.conf /etc/nginx/api-location.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80
