FROM redis:8-alpine

EXPOSE 6379

# Append-only file keeps data across container restarts
CMD ["redis-server", "--appendonly", "yes"]
