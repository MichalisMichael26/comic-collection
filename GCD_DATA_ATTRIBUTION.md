# Grand Comics Database integration

ComicVerse uses the read-only public Grand Comics Database REST API v2 for user-initiated searches and record lookups.

- API documentation: https://github.com/GrandComicsDatabase/gcd-django/wiki/API
- Public API base: https://www.comics.org/api/v2/
- Data attribution and licence: Grand Comics Database, CC BY-SA 4.0.
- Cover images: not downloaded, copied, embedded, or mirrored by this integration. GCD states that cover thumbnails are for identification and that image rights remain with the respective copyright holders.
- Rate limiting: the documented anonymous allowance is 30 requests per hour per IP. ComicVerse caps its own uncached requests at 24 per hour per running instance and caches results for up to six hours.
- Scope: on-demand search of series, creators, characters, publishers, universes, story arcs, features, groups, and stories; series issue lists; direct ISBN/barcode issue lookup; issue/story detail.
- No bulk harvesting, background crawling, automatic imports, or modification of GCD records.
- GCD results remain external bibliographic references. They do not automatically become verified local catalogue entries, exact-printing matches, or proof of a physical copy.
- No personal collection or ownership data is sent to GCD.
