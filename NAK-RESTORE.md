# Rehearse an archive restore with nak

This exercise uses two loopback relays and two synthetic Nostr events. It was
verified with [nak v0.22.3](https://github.com/fiatjaf/nak/releases/tag/v0.22.3).
Install nak, Python 3 and jq first. Work from the root of this repository.

## Generate and export

In one terminal, generate two test events and start the source relay. The
fixed signing key below is public and is suitable only for the local exercise.

```sh
demo_dir="$(mktemp -d)"
demo_key="$(printf '%064d' 1)"
nak event --sec "$demo_key" -k 1 --ts 1767225600 -c 'Synthetic archive event one' </dev/null > "$demo_dir/seed.jsonl"
nak event --sec "$demo_key" -k 1 --ts 1767225601 -c 'Synthetic archive event two' </dev/null >> "$demo_dir/seed.jsonl"
nak serve --hostname 127.0.0.1 --port 10547 --events "$demo_dir/seed.jsonl"
```

With the relay running, use another terminal to fetch its events, create a
receipt, and verify the copied export. The final command should report a
mismatch and exit with status 1.

```sh
archive_dir="$(mktemp -d)"
nak req -k 1 ws://127.0.0.1:10547 > "$archive_dir/export.jsonl"
python3 archive-check.py seal "$archive_dir/export.jsonl" "$archive_dir/export.receipt.json"
cp "$archive_dir/export.jsonl" "$archive_dir/candidate.jsonl"
python3 archive-check.py verify "$archive_dir/candidate.jsonl" "$archive_dir/export.receipt.json"
head -n 1 "$archive_dir/export.jsonl" > "$archive_dir/truncated.jsonl"
python3 archive-check.py verify "$archive_dir/truncated.jsonl" "$archive_dir/export.receipt.json"
```

## Replay and compare

Start a fresh relay in a third terminal.

```sh
nak serve --hostname 127.0.0.1 --port 10548
```

Return to the export terminal. Replay the verified copy and compare sorted
event IDs. An empty diff and a count of two confirm this rehearsal.

```sh
nak event ws://127.0.0.1:10548 < "$archive_dir/candidate.jsonl"
nak req -k 1 ws://127.0.0.1:10548 > "$archive_dir/restored.jsonl"
jq -rs 'map(.id) | sort' "$archive_dir/export.jsonl" > "$archive_dir/source-ids.json"
jq -rs 'map(.id) | sort' "$archive_dir/restored.jsonl" > "$archive_dir/restored-ids.json"
diff -u "$archive_dir/source-ids.json" "$archive_dir/restored-ids.json"
jq length "$archive_dir/restored-ids.json"
```

Stop both relays with Ctrl+C. The receipt checks the original export bytes.
For a restore, compare event IDs separately because the destination relay can
return the same events in a different order.
