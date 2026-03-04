#!/bin/bash
# Usage: ./scripts/setup-ssl.sh yourdomain.com

DOMAIN=$1
if [ -z "$DOMAIN" ]; then
    echo "Usage: $0 <domain>"
    exit 1
fi

echo "Setting up SSL for $DOMAIN..."

# Replace placeholder in nginx config
sed -i "s/YOUR_DOMAIN/$DOMAIN/g" nginx/nginx-ssl.conf

# Run certbot
docker run --rm \
    -v $(pwd)/nginx/certs:/etc/letsencrypt \
    -v $(pwd)/nginx/certbot-www:/var/www/certbot \
    -p 80:80 \
    certbot/certbot certonly \
    --standalone \
    --email admin@$DOMAIN \
    --agree-tos \
    --no-eff-email \
    -d $DOMAIN

echo "SSL setup complete! Update docker-compose.prod.yml to mount certificates."
echo "Add to nginx volumes:"
echo "  - ./nginx/certs:/etc/letsencrypt:ro"
echo "  - ./nginx/certbot-www:/var/www/certbot:ro"
