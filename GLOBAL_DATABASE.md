# ComicVerse Global Database

The application can run without PostgreSQL. The existing version-controlled public catalogue and cover provenance remain available.

## Separate infrastructure
- Provision a dedicated ComicVerse PostgreSQL instance; never reuse clinical or school databases.
- Configure `COMIC_DATABASE_URL` using Render's secret environment configuration.
- Run `python global_database.py` in the deployed environment to seed public catalogue records and inspect counts.
- Re-run the import after local catalogue changes. It upserts records without deleting prior entries.
- For moderation, configure `COMIC_VAULT_PASSWORD` and `COMIC_VAULT_SESSION_SECRET` securely; see `/api/catalog-feedback/review`.

## Data boundaries
- `comic_public_catalog`: local public edition metadata, source and cover reference only.
- `comic_archive_cache`: Open Library query snapshots for at most 24 hours, at most 1024 entries; no image files copied. Expired entries are excluded from retrieval. Jikan remains memory-cached pending source-policy review.
- `comic_catalog_feedback`: anonymous reports awaiting review.
- Personal collection and sync data are not included in the public import.

## Operation
The public catalogue remains readable if the optional database is unavailable. External queries retain their existing memory cache. Persistent cache is a fallback, not proof of completeness or verification of third-party records.
A dedicated persistent instance and actual import must be verified before describing the database as live. The database is not yet a comprehensive international catalogue.
