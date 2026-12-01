# Preservation record

Adapted from [Archivematica](https://github.com/artefactual/archivematica) (ideas only; it is AGPL-3.0, no
code was copied) and the standards it uses: PREMIS 3 event types and BagIt (RFC 8493) checksum manifests.

| Archivematica | Atlas |
| --- | --- |
| Transfer, checksums verified on ingest | `data/raw/` + `data/manifest.json` (URL, HTTP status, SHA-256, vintage at download) |
| AIP (archival package) | `data/raw/` + `data/manifest.json`, never committed |
| DIP (access copy) | `web/public/data/` (the published bundle) |
| PREMIS events with agent and outcome | `events` in `web/public/data/preservation.json` |
| Fixity check | every file in `data/raw/` re-hashed and compared with the manifest |
| Format identification and validation | file signature (first bytes); ZIP/XLSX CRCs, JSON/GeoJSON parse, CSV character set, PDF trailer, TIFF header, complete HTML |
| BagIt payload manifest | `bundle`: SHA-256 and size of every published data file, plus a Payload-Oxum |

## Commands

```powershell
.venv\Scripts\python -m pipeline.builders.preservation           # write preservation.json (also the last step of run_phase3)
.venv\Scripts\python -m pipeline.builders.preservation --check   # re-verify everything later; writes nothing
```

Both exit 1 on any fixity, format or bundle failure. `pipeline/verify/test_preservation.py` checks that the
published files still match the record, that every source passes, and that a single changed byte is caught.

## In the atlas

Field guide → Limits & sources → **Preservation record**: the events in plain words (EN/FR) and a button
that re-computes each data file's SHA-256 in the reader's browser (SubtleCrypto) and compares it with the
record. The record is fetched only when that section is opened.

## Found on the first run (2026-11-30)

All 80 source files matched the checksums taken at download. Six NSERC/SSHRC grant CSVs in
`data/raw/open_canada/` are Windows-1252, not UTF-8; the record notes "decode as cp1252" so the future
grant crosswalk (federal reach layer) reads accented names correctly.
