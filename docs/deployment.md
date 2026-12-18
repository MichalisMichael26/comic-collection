# ComicVerse deployment

The production application is built from the `main` branch and runs `gunicorn --bind 0.0.0.0:8000 app:app`.

The GET `/api/sync/status` endpoint is used as the container health check. A successful response indicates that the application is responding; it does not, by itself, confirm that cloud synchronization has been enabled.

Production repository updates are delivered to Coolify through a signed GitHub push webhook. Keep the webhook secret out of source control. Verify deployment logs, health checks, and the public application before retiring an older deployment.
