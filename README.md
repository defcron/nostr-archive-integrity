# Nostr Archive Integrity Check

This Python 3 prototype records a SHA-256 digest and event count for a local Nostr NDJSON export. Create the receipt immediately after exporting. Keep it separately in a trusted location, then use it before restoring from a copied archive.

```sh
python3 archive-check.py seal backup.ndjson backup.receipt.json
python3 archive-check.py verify backup-copy.ndjson backup.receipt.json
```

Each event occupies one JSON line. Blank lines count toward the byte digest. Reordering rows, changing line endings, or losing one complete event changes the digest. The command reads the archive locally and prints no event content. It exits with 1 for a mismatch and 2 for unreadable or malformed input. The archive is never edited.

Run `python3 -m unittest -v test_archive_check` to rehearse a restore with synthetic event IDs. The tests include a valid copy, loss of a complete event, reordering without a count change, invalid receipt fields, and an attempt to overwrite a receipt.

The receipt covers the original export bytes. It cannot tell whether the original export captured all available relay history. Event IDs are counted and checked for form. Use the importing client to validate the signatures and the authors of the events. A receipt stored with a mutable archive can be replaced by anyone who can write to both.

## Rehearse a restore

The [nak guide](NAK-RESTORE.md) exports from a local Nostr relay, checks a
copied archive, and compares event IDs after replay to a fresh relay.
With nak v0.22.3 on `PATH`, run `python3 rehearse_nak.py` to repeat the
loopback rehearsal and its missing-event check in one command.

## Support this work

Sponsor development of client compatibility fixtures and restore documentation through [GitHub Sponsors](https://github.com/sponsors/defcron). For questions about an export format or a restore workflow, email [Jeremy Carter](mailto:jeremy@jeremycarter.ca).

Released under the [MIT license](LICENSE). Copyright 2026 Jeremy Carter.
