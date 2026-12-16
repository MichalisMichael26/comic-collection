# ComicVerse catalogue audit — 2026-12-16

Baseline: GitHub Actions run 49857794721, artifact catalog-integrity.
365 local records; 349 with an image, 16 without. 185 were labeled publisher before the provenance rule change, but 181 of those lacked a matching repair source record. Four source records exist. Four records have conflicting files. No byte-identical displayed covers were detected. These are technical results, not visual or copyright certification.

## Missing covers (16)
| ID | Title | Candidate evidence / next action |
|---|---|---|
| arkas/11 | Μαλλί με Μαλλί | [Creator shop](https://arkas.gr/product/αρκασ-μαλλί-με-μαλλί/) and [Patakis](https://www.patakis.gr/books/9786180715576-malli-me-malli-epitomo/); confirm edition/ISBN. |
| arkas/13 | Ο Παντελής και το Λιοντάρι | [Bibliographic record](https://www.bibliography.gr/books/o-pantelhs-kai-to-liontari); confirm publisher/ISBN and cover. |
| arkas/16 | Το Μικρό και το Μεγάλο | [Candidate Ethnos edition](https://oldbookskaramouzas.com/arkas-to-mikro-kai-to-megalo-ethnos-mg-000-649); confirm edition before using. |
| arkas/17 | Ο Προφήτης | Confirm exact edition and source. |
| arkas/22 | Ζώα Πολιτικά | [Public catalogue](https://www.public.gr/product/comics/greek-comics/arkas/zoa-politika/1130771); confirm edition and permission. |
| arkas/24 | Η Ρόζα | Distinguish series from individual volumes. |
| arkas/25 | Ο Ιεροεξεταστής του Αρκά | Distinguish series from individual volumes. |
| arkas/26 | Θανασάκης | Distinguish series from individual volumes. |
| arkas/27 | Ο Θεός αγαπάει τα χρυσόψαρα | [Publisher record](https://www.patakis.gr/books/9786180713046-o-theos-agapaei-ta-chrysopsara/); confirm edition. |
| iznogoud/2 | Οι συνωμοσίες του μεγάλου Βεζίρη Ιζνογκούντ | [Biblionet](https://www.biblionet.gr/οι-συνωμοσιες-του-μεγαλου-βεζιρη-ιζνογκουντ-199459); confirm ISBN. |
| dc-comics/5 | Batman: Αποστολή Αυτοκτονίας | [Public catalogue](https://www.public.gr/product/comics/greek-comics/super-hero/batman-apostoli-autoktonias/1301481); confirm edition. |
| dc-comics/11 | Wonder Woman: The Hiketeia | [Anubis Greek edition](https://anubis.gr/product/wonder-woman-iketia/); verify whether record refers to Greek or original edition. |
| dc-comics/12 | Strange Adventures | Confirm original or translated edition and volume. |
| marvel/3 | Thor: Η Εποχή του Κεραυνού | Confirm ISBN and exact publisher. |
| marvel/7 | Wolverine: Old Man Logan | Distinguish Hachette, original and other editions. |
| marvel/12 | Amazing Spider-Man: Red Goblin | Confirm volume, edition and source. |

## Acceptance checklist
- Every displayed image: verify its exact edition against a reliable bibliographic record; retain source URL, ISBN if known, and matching file path. Check usage rights separately.
- Review conflicting files and possible near-duplicates; exact hash checks alone cannot find edited copies.
- Verify titles, issue numbers, edition types, authors, publisher and language; never invent missing metadata.
- Compare each series against an authoritative checklist, distinguish full catalogues from selections.
- Test public/private navigation, all local cover HTTP responses, responsive views and keyboard controls.
- Verify external sources live, 3D rendering on real devices, loading performance and international language consistency.
- Do not claim completion until manual checks and new deployment verification are done. No cover is approved by this checklist alone.
