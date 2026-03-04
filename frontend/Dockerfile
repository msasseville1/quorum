# Build stage
FROM node:20-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

# Production stage - just output the build artifacts
# Nginx will serve them via a volume copy
FROM alpine:3.19
COPY --from=build /app/dist /usr/share/nginx/html
