# ComicVerse catalogue audit

## 2026-12-18 — Asterix edition enrichment and comparison

- Live cover-quality page: 365 catalogue records, 272 recorded selected-image sources, 3 representative records and 90 available images awaiting source/visual verification.
- 65 additional distinct ISBN-13 edition records attached to all 41 Asterix catalogue entries. Total: 120 distinct validated ISBN-13 records across 69 dossiers. Sources: Hachette UK publisher catalogue, library catalogues, Open British National Bibliography and a bookseller for one record. One ISBN-10 was converted to ISBN-13 with the check digit recalculated.
- Edition records describe related English-language publications, including ebook, paperback and hardcover. They are not evidence of an exact match to the selected Greek cover. For Hachette UK listings the publisher field names the parent publishing group listed by the catalogue.
- Bibliographic evidence comparison supports up to three records (including those requiring verification), showing source and status individually. Live browser test compared three editions of Asterix the Gaul, with no console errors.
- ISBN camera scanning uses native browser BarcodeDetector if supported. Manual ISBN entry remains available on other browsers; physical camera testing is outstanding.
- Latest live counts show 136 additional references to verify, 135 dossiers with such references, and 67 legacy cover-source mismatches to reconcile. The existing per-series table below is historical.

## Historical snapshot 2026-12-17

Latest verified GitHub Actions artifact: run 50054513193, `catalog-integrity`.

## Current technical snapshot — post-source refresh 2026-12-17

Latest integrity artifact: GitHub Actions run 50063406735.

- **365** catalogue entries.
- **269** entries have a recorded source associated with the currently selected cover file.
- **93** entries have an image but still lack a matching source record and need manual edition/visual verification.
- **3** series-level records are explicitly labelled as representative volumes/covers.
- **159** source records are retained in `repair_sources.json`.
- **55** bibliographic edition records across **28** catalogue dossiers, with ISBN-13 checksum validation.
- **0** perceptual duplicate candidates among selected display images.
- **0** repeated image URLs among selected display images.
- **70** legacy manifest source-path mismatches remain; these are not treated as active cover sources.
- **87** missing/mismatched source-path flags remain within selected verified-folder images.
- Two series-level Arkas representative images (Rosa and Inquisitor) remain unavailable.

### Current coverage by series

| Series | Source-linked | Needs source/visual review | Representative |
|---|---:|---:|---:|
| Arkas | 19 | 5 | 3 |
| Asterix | 40 | 1 | 0 |
| DC Comics | 16 | 0 | 0 |
| Idefix | 2 | 0 | 0 |
| Iznogoud | 27 | 3 | 0 |
| Lucky Luke | 88 | 2 | 0 |
| Marvel | 14 | 0 | 0 |
| Marvel Graphic Novel | 43 | 77 | 0 |
| Rantanplan | 16 | 1 | 0 |
| Sherlock Holmes | 4 | 0 | 0 |
| Zelda | 0 | 4 | 0 |

The status "source-linked" means a URL is associated with the selected image path. It does **not** by itself prove an ISBN/printing match or copyright permission. A perceptual duplicate scan is a technical aid, not a full human visual audit.


## Recent work completed

- Added publisher-backed Arkas edition dossiers for 11 catalogue records: 8 Rosa volumes, 10 Inquisitor volumes, 2 Thanasakis volumes, plus individual collected editions for Isovitis, Low Flights, Kastrato, Synomilikoi, Epikindyna Nera, Malli me Malli, Ta Mavra and The Goldfish.
- Added 18 Marvel/DC edition records using Penguin Random House Comics Retail sources, including separate formats and printings for Civil War, Infinity Gauntlet, Secret Wars, Red Son, The Dark Knight Returns and Three Jokers.
- Added all four VIZ Media Zelda Legendary Edition volumes with ISBN, release date, page count, format and creators.
- Added a visible total for documented related editions and per-dossier edition counts.
- Connected source URLs from the cover manifest to the actual selected image path. This raised source-linked image records from 21 to 132 without treating them as exact-edition matches.
- Added caching and removed full pixel decoding from the archive-wide inventory scan. Recent Render request logs show homepage responses mostly in tens to hundreds of milliseconds after warm-up, compared with earlier 21–25 second requests.

## Historical cover gaps from 2026-12-16

The 16 entries below were previously missing local image files. The current technical audit no longer classifies them as missing-file records; some now have local images and two series-level entries use representative covers. Their exact physical editions and cover matches remain subject to visual verification.

| ID | Title | Remaining verification |
|---|---|---|
| arkas/11 | Μαλλί με Μαλλί | Confirm exact Patakis edition and cover match. |
| arkas/13 | Ο Παντελής και το Λιοντάρι | Confirm publisher, ISBN and exact cover. |
| arkas/16 | Το Μικρό και το Μεγάλο | Confirm exact edition before using the candidate source. |
| arkas/17 | Ο Προφήτης | Resolve the two different ISBN/publisher candidates. |
| arkas/22 | Ζώα Πολιτικά | Confirm edition and cover provenance. |
| arkas/24 | Η Ρόζα | Series-level record; individual volumes must remain distinct. |
| arkas/25 | Ο Ιεροεξεταστής του Αρκά | Series-level record; individual volumes must remain distinct. |
| arkas/26 | Θανασάκης | Series-level record; individual volumes must remain distinct. |
| arkas/27 | Ο Θεός αγαπάει τα χρυσόψαρα | Match the displayed cover to the Patakis edition. |
| iznogoud/2 | Οι συνωμοσίες του μεγάλου Βεζίρη Ιζνογκούντ | Confirm ISBN and exact Greek edition. |
| dc-comics/5 | Batman: Αποστολή Αυτοκτονίας | Confirm the Greek edition and cover. |
| dc-comics/11 | Wonder Woman: The Hiketeia | Distinguish Greek and original-language editions. |
| dc-comics/12 | Strange Adventures | Distinguish original and translated editions. |
| marvel/3 | Thor: Η Εποχή του Κεραυνού | Confirm ISBN and exact publisher edition. |
| marvel/7 | Wolverine: Old Man Logan | Distinguish Hachette, original and other printings. |
| marvel/12 | Amazing Spider-Man: Red Goblin | Confirm collected volume, edition and source. |

## Acceptance checklist

- Visually compare every displayed cover with the exact title, ISBN and printing; do not infer edition from a similar cover.
- Retain a source URL and matching file path for every image; separately record rights/usage status.
- Resolve source-path mismatches and review conflicting files and near-duplicates; hash checks alone cannot find edited copies.
- Verify titles, issue numbers, edition types, authors, publisher, language and pagination.
- Compare each series against an authoritative checklist; distinguish complete bibliographies from selections.
- Test public/private navigation, all image responses, responsive views, keyboard controls and language switching.
- Recheck external source links, 3D rendering on real devices, loading performance and international language consistency.
- Do not claim completion until manual checks and a new deployment verification are done. Technical source traceability does not certify the exact physical copy.


## Perceptual duplicate and evidence-review pass — 2026-12-17

Added a 64-bit difference-hash visual similarity scan to catch near-identical cover files even when their JPEG/PNG bytes differ. Added a separate repeated-image-URL audit, because repeated source URLs can indicate a cover assigned to multiple different issues even when file hashes differ. The cover review screen now exposes source links, related edition ISBNs, unconfirmed candidates, representative-volume labels, and filters for visual review, source-linked records, edition dossiers and representative volumes. The repair workflow now rechecks records whose exact image URL is reused across multiple catalogue entries; it will only save a replacement after the existing exact-title/source and portrait-image validation succeeds. No image is approved merely because a related ISBN exists.


## Exact-source cover refresh — 2026-12-17

The safe repair workflow completed successfully and wrote **55 source-linked cover records** for existing selected cover files, including 12 Lucky Luke issues and 42 Marvel Graphic Novel issues, plus the Thanasakis representative volume. The selected files are retained in the repository under their verified paths. The current source registry now contains 76 records. Two series-level Arkas tiles (Rosa and Inquisitor) remain without an independently retrievable representative image; their individual volume dossiers remain available. The repair workflow validates title-specific product pages or the indexed Greek Hachette release number, checks portrait dimensions, and rejects exact byte duplicates before saving.

The audit now separates active selected-image sources from legacy manifest URLs whose paths point to older, non-selected files. Repeated URLs in the legacy manifest are not treated as proof of duplicates in the active display. A perceptual hash scan of the selected display files found no duplicate candidates in the latest run before this source refresh.


## Post-repair audit snapshot — 2026-12-17

Latest selected-cover audit (run 50061038910) reports 365 catalogue entries: 186 with a recorded selected-image source, 176 with an image but without a matching source record, and 3 representative-volume records. It found **zero** perceptual duplicate candidates and **zero** repeated image URLs among currently selected files. It separately identified 86 legacy manifest source URLs whose recorded paths no longer match the selected cover file; these are now surfaced in the Cover Quality Center as explicitly unverified legacy candidates, separate from active source links. 176 selected covers still need manual edition/visual matching; source traceability alone does not certify the ISBN or printing.


## Exact-source matching wave 2 — 2026-12-17

The safe repair workflow successfully source-matched 84 additional selected-cover records: 40 Asterix, 26 Iznogoud, 16 Rantanplan, one Idefix, and the Thanasakis representative volume. The current source registry has 159 records. Seven entries remain unresolved in this wave: Asterix 17; Iznogoud 1, 8 and 30; Rantanplan 17; and the two unavailable Arkas series representative images (Rosa and Inquisitor). The selected-image audit after this wave reports zero perceptual duplicate candidates and zero reused active image URLs.


## Bibliographic reference expansion — 2026-12-17

Added 77 volume-number/title reference candidates for the Greek Hachette/Anubis Marvel Graphic Novel Collection, using the GreekComics catalogue thread that documents the 120-volume Greek series. These are secondary bibliographic references only: they do not supply individual ISBNs and do not verify the currently selected cover image or a specific printing. Added additional ISBN-level edition candidates for Lucky Luke #1 and #6, Iznogoud #1, #8 and #30, and Rantanplan #17. Enriched existing Patakis Arkas dossiers with publisher-confirmed first-publication month, page count, format, dimensions and creator data for Isovitis, Low Flights, Kastrato and Epikindyna Nera. No cover-source status was upgraded by these bibliography-only additions.


## Marvel Hachette issue-level metadata — 2026-12-17

Added detailed issue-level reference metadata for Greek collection volumes 2–15 (where included in the audited missing-source queue) and 19, 20, 22, 24–27: original title, collected story material where stated, writer, artist, original story year, Greek release date, series publisher, language, binding, page count and dimensions. These are secondary bibliography records from the GreekComics release list; they do not prove exact cover-to-copy identity or ISBN. The remaining selected volumes in the 77-item review queue still need the same metadata enrichment and visual cover/source verification.


## Marvel Hachette bibliography — remaining 59 issue records — 2026-12-17

Added the Greek title, original title, creator credits as listed in the secondary source, original story year, and Greek collection release date for the remaining 59 records in the 77-item no-image-source review queue. Creator credits are intentionally stored as a combined list because the cited release index does not consistently separate writer and artist roles. The exact printed copy and exact cover match remain unconfirmed until image-level comparison and publisher/collector evidence are completed.


## Complete Greek Hachette Marvel collection reference — 120/120 — 2026-12-17

Completed the issue-level secondary bibliography for all 120 volumes of the Greek Official Marvel Graphic Novel Collection: Greek collection title, original title, creators as listed, original story year, Greek release date, publisher, language, hardcover format, 168 pages, dimensions 17.6 × 26.5 cm and ISSN 2612-775X. The source describes the 120-volume Greek series and provides 120 front and 120 back covers. The 120 records are bibliographic references, not proof that the currently stored local image is the exact cover of a specific printing; image matching and copy-level verification remain separate tasks.


## Marvel Hachette cover-source verification — volumes 1–4 — 2026-12-17

Compared the repository's local cover images for volumes 1–4 against the corresponding front-cover images linked from the GreekComics collection gallery. The visible cover artwork, title lettering, creator credits and series masthead match for all four. Volume 1 already had a recorded source; matching source and direct image references were added for volumes 2–4. This verifies the selected image against the cited cover image, but does not independently establish a particular printing or physical copy.


## Grand Comics Database API v2 — on-demand integration

Added a read-only, human-initiated GCD API v2 connector to the World Archive. Search now covers series, creators, characters, publishers, universes, story arcs, features, groups and stories; series records can open issue indexes and issue-level story details. The connector is not a bulk import and does not alter the 365 local catalogue records. It applies a 24-request/hour local ceiling against the documented 30/hour anonymous limit and a six-hour bounded cache. GCD bibliographic data is attributed under CC BY-SA 4.0. GCD cover scans are not embedded or mirrored; image rights remain with their respective holders. All external GCD records remain discovery references until independently reviewed and explicitly added to the curated catalogue.
