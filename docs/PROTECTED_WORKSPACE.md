# Encrypted local workspace and recovery

This optional single-user mode is for fictional case-v2 revisions on a local POSIX filesystem with private permissions, directory locking and atomic rename. Keep real client data out. The existing unencrypted mode still works for earlier examples. Use --vault explicitly each time. If access fails, the encrypted commands do not open an unencrypted copy. Install the dependency in a dedicated environment.

```sh
python3 -m pip install -r requirements-vault.txt
BASE="$(mktemp -d)"
python3 -m src.workspace --root "$BASE/live" --vault init
python3 -m src.workspace --root "$BASE/live" --vault import --case examples/workspace-case-synthetic.json --request-id first
python3 -m src.workspace --root "$BASE/live" --vault verify
python3 -m src.workspace.app --root "$BASE/live" --vault
python3 -m src.workspace --root "$BASE/live" --vault backup "$BASE/recovery"
```

Temporary storage is for exercises only. Choose a new, strong and unique passphrase with at least 16 characters. Use an approved password manager. The command requires a secure interactive terminal and does not accept secrets on the command line. Opening a vault requires local filesystem ownership and knowledge of its passphrase. This establishes access to the data, without establishing professional identity or independent approval. Close the viewer before leaving. The encrypted graphical session also closes after five minutes without a key, mouse button or wheel event. Terminal sessions require manual exit. No network login or multi-user roles are provided.

## Recovery drill

1. Retain the backup SHA-256 and logical snapshot digest from backup in a separate protected record. Store the recovery passphrase independently of the live credential. Move the backup folder to separate protected storage while preserving owner-only modes. Backups are full copies and have no automatic deletion schedule.
2. Reconcile retention decisions and holds before restoration. Never restore an old copy over current work. Supply the retained archive hash below. Enter a new workspace password and then the original recovery password. Existing destinations are rejected.
3. Compare the returned counts and snapshot digest against the protected record. Reopen a blocked case, compare its revision history and review current authorities and outstanding changes before relying on any status. A digest mismatch, interrupted write or unreadable revision requires investigation. Preserve the original.
4. To migrate or rotate keys use a new directory. Migration reads a consistent unencrypted pilot database without altering it. For rotation back up the existing vault with a separate recovery secret and restore using a fresh live secret. The old data and all backups remain usable under their old credentials. Manage retention and revocation separately.

```sh
python3 -m src.workspace --root "$BASE/restored" --vault restore "$BASE/recovery" "$EXPECTED_BACKUP_SHA256"
python3 -m src.workspace --root "$BASE/restored" --vault verify
python3 -m src.workspace --root "$BASE/migrated" --vault migrate "$OLD_FICTIONAL_WORKSPACE"
```

## Scope and failure handling

The encrypted object contains all case revisions, embedded sources and the request journal. SQLite is rebuilt in memory from bounded logical records under the application schema. Checks include contiguous histories, original case and report digests, parent relationships, request fingerprints, foreign keys and database integrity. Maximum 4,096 revisions, 2 MiB per case and 32 MiB total logical stream. More data requires a reviewed migration. A validator change that changes a historical report can prevent opening. Retain the original program revision and verify recovery before upgrades.

The versioned envelope uses [Argon2id](https://cryptography.io/en/latest/hazmat/primitives/key-derivation-functions/) with 64 MiB, three passes, four lanes and a random 16-byte salt, followed by [AES-256-GCM](https://cryptography.io/en/latest/hazmat/primitives/aead/) with a fresh 12-byte nonce. The authenticated header distinguishes live and recovery data. Only encrypted bytes reach the replacement file. An interrupted operation may leave ciphertext in the directory. After any write error verify the store and retry using the same request ID. Never remove a file solely because a write reported an error.

The original inputs, standalone workflow requests, authority ledger, rendered previews, Word files and terminal output are outside this vault. Protect them separately. No guarantee covers compromised hosts, memory or swap, rollback of an entire valid vault, deletion by an authorised local user, or loss of both credentials. No remote recovery service or master key exists. A production rollout needs independent assurance, controlled key custody, retention enforcement, restore exercises, user access management and an approved legal data environment.
