# ComicVerse — Powered by MMVerse

**Every Comic. Every Universe. Every Story.**

Approved product direction: a global comics encyclopedia, immersive interactive museum and everyday collector's tool. Visual direction: cinematic, premium, geek, coherent across all pages; realistic cover imagery, interactive galleries, 3D exhibits, accessible keyboard and touch controls; responsive mobile/tablet/desktop. No childlike or disconnected visual styles.

## Roadmap
1. Global encyclopedia: accurate title/issue/edition/printing relationships, publishers, creators, characters, countries, languages, dates, source-linked authentic covers; complete series checklists where verified. Search across all fields. Distinguish locally held data from external discovery, and never describe incomplete coverage as complete.
2. Collector workspace: inventory, duplicates, wishlist, condition, edition-specific sales evidence and later valuation based on comparable actual sales. Image recognition as candidate matching, not guaranteed identification.
3. Museum: Marvel, DC, Disney, European, Manga, Greek, Golden Age, Rare & Legendary Editions. Interactive rooms, rotation/zoom, historical context and optional schematic 3D backs clearly marked. Preserve accessible 2D fallback.
4. Legends: curated historic issues, character debuts and chronology; evidence for rarity, variants and auctions. No fabricated numbers or generated substitutes for authentic covers.
5. Community: collection sharing, curated corrections, contributor moderation, privacy and security, opt-in. No public sharing by default.
6. Business: Free encyclopedia/museum; potential Plus collector functions, Pro research/AI, eventual mobile apps and marketplace. No paid services, new infrastructure or payment activation without owner approval.

## Release gates
- Verify factual claims and separate issue, edition, cover and individual copy. Unknown data remains unknown.
- Confirm copyright/permissions before publishing cover assets; use links when permission is unclear.
- Maintain zero unnecessary paid dependencies, bounded caches and independent catalogues where licensing allows.
- Test real interactions, accessibility, mobile layouts, performance, data persistence and live deployment; report any unresolved failures.
- Prioritize completeness and trust before monetization. Preserve current collection data and ownership state.

First implementation: curated Hall of Legends with timeline, filters, source links and historic issue research. Expand only with documented evidence.

## Owner-approved immersive experience — 17 December 2026
The application must feel like entering a cinematic physical museum / theme park, NOT a conventional website with a menu of cards. The spatial entrance and actual exhibition rooms are the primary navigation. Visitors look around, approach architectural gateways and enter them, walk through exhibits, interact with display cases, inspect authentic covers and move to neighbouring rooms. Marvel (red industrial metropolis), DC (blue nocturnal metropolis), Manga (Japanese gallery), Disney (warm classical hall), European and Greek comics, and Hall of Legends (dark navy, gold, archival museum) each have a distinctive atmosphere under one coherent premium ComicVerse identity. The collector's private studio is an experience, not a generic dashboard. No childlike icon grids, generic menu tiles or static lists as the primary experience. Direct search, accessible text links and research filters remain available as secondary utilities; do not remove working functionality. Actual WebGL movement when supported; fast accessible spatial fallback otherwise. Never use a fabricated historical cover. Keep existing data, URLs and ownership records. Improve the whole site incrementally, not just the landing page. No additional paid services without explicit approval.

## Continuous world, not a collection of web pages
The owner's clarification is that distinct page layouts themselves break immersion. The main URL must open one persistent, full-viewport museum scene. Room transitions, display inspection, research and collector interactions stay inside the same document/scene; use in-world doors and objects, a discreet HUD, and temporary overlays instead of page changes. Keep traditional catalogue and account tools as optional accessible secondary views, preserving all data and old links. A page with decorated navigation cards is not an acceptable substitute for a continuous environment.

## Refined entrance — owner feedback
The immersive VR-style museum must NOT be the homepage or required navigation. The public home is a calm, cinematic editorial experience with authentic covers, direct search, user-controlled interaction, no automatic camera movements, no portal carousel and no WebGL initialization. The immersive museum remains an optional separate destination at /museum. Keep continuous navigation inside that museum, but offer ordinary accessible research and collection tools directly. This clarification supersedes earlier requirements making the museum the default entrance.

## Homepage readability and language
Preserve the large central cover and keep its caption, arrows and all text outside the artwork bounds at every viewport. English is the default homepage interface, with an explicit EN/EL choice. Preserve original bibliographic titles and actual printed cover languages rather than inventing translated editions. The homepage is not the VR menu.

## ComicVerse visual identity
Use the owner-approved first illustrated ComicVerse multiverse logo (17 December 2026), stored unchanged as static/comicverse-logo-approved.png. Supersedes the former abstract emblem. The same artwork is used on every public and collector screen, with optimized size and padded square derivatives for favicons and search metadata, and a fitted sharing image. Keep the approved image proportions; no duplicate wordmark or arbitrary recolouring.

## Unified navigation
The homepage and every destination must use the same persistent global header, logo, menu order, labels and EN/EL choice. Never substitute a different navigation style after entering the catalogue. The optional 3D museum and private collection tools are secondary experiences within the same brand, not separate navigation systems. Keep all existing functionality reachable.

## Collector-first daily experience
The homepage should give real reasons to return: daily comic, documented history, genuine recent additions, useful search and focused discovery, with no unsolicited motion. Do not equate catalogue additions with new publications, or imply rarity without evidence. Use the same design and navigation throughout. Prioritize edition-level accuracy, collection coverage, clear provenance and collector utility over cosmetic quantity.

## Edition dossiers
Every catalogue entry should have a consistent evidence-led collector dossier: original issue identity, edition/ISBN, publisher, country/language, date, creator roles, format/pages, collected issue range, printings and variants, cover source, personal copy and comparable sales. Never substitute internal catalogue numbering for original issue numbering. Keep unconfirmed candidates separate; no inferred rarity or fabricated values.


## International source integration — 17 December 2026

The World Archive now includes an on-demand, read-only integration with the Grand Comics Database REST API v2. It supports human-initiated discovery of series, creators, characters, publishers, universes, story arcs, features, groups and stories; series records can open issue indexes and issue/story details. Results remain attributed external bibliography and do not silently become curated local catalogue records. GCD data is attributed under CC BY-SA 4.0. Cover scans are not embedded, downloaded or mirrored because image rights remain with their respective holders. The connector observes the documented anonymous rate limit, applies a lower local request ceiling and a bounded cache, and does not bulk-harvest or send personal collection data.
