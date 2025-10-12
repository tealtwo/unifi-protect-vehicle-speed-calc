#!/bin/bash
# UniFi AI Key Deployment Script
# This script rebuilds and deploys the Docker container while preserving data

set -e  # Exit on error

echo "🚀 UniFi AI Key Deployment"
echo "=================================="
echo ""

# Stop and remove existing container
echo "📦 Stopping existing container..."
docker-compose down || true

# Rebuild the image
echo "🔨 Building new Docker image..."
docker-compose build --no-cache

# Start the container with persistent volumes
echo "▶️  Starting container with persistent volumes..."
docker-compose up -d

# Show logs
echo ""
echo "📋 Container logs:"
docker-compose logs --tail=30

echo ""
echo "✅ Deployment complete!"
echo "🌐 Web interface: http://localhost:8081/detections"
echo "💾 Database persists in Docker volume: unifiprotectspeedvehiclespeedcalculcator_unifi-data"
echo ""
echo "📊 To view logs: docker-compose logs -f"
echo "🛑 To stop: docker-compose down"
