# Registry index signing runbook (maintainer)

Status: **prepared, not yet executed.** The live registry index
(`https://zepalang-dev.github.io/zepa-packages/index.json`, repo
`ZepaLang-Dev/zepa-packages`) is checksum-only: no `index.json.asc`
is published, no fingerprint is pinned in the binary, and the CLI
has no OpenPGP verifier yet, so a present signature reports
`unverified`, never `verified`
(see `docs/REGISTRY_INDEX_SIGNING_CACHE_EN.md`). This runbook is
the maintainer procedure for closing that gap in the safe order.
Nothing here authorizes generating a new key, moving a private
key, or publishing a fingerprint that the key holder has not
confirmed out of band.

## Ground rules

- The private signing key never enters a repository, CI secret
  store for the registry repo, chat, or this document. Signing is
  a local maintainer action; only `index.json`, `index.json.asc`,
  and the **public** key are published.
- Sign the exact bytes that will be served. Never re-serialize,
  pretty-print, or line-ending-convert `index.json` after signing;
  any byte change invalidates the signature and requires re-signing.
- `index.json` and `index.json.asc` are published in the **same
  commit**. A commit that changes the index without re-signing is
  a broken registry for `--require-signature` users.
- Do not bake a fingerprint into the binary, docs, or release
  notes until the key holder confirms the full 40-hex value out of
  band. A fingerprint that appears in a test fixture is not a
  confirmed maintainer fingerprint.

## One-time setup (key holder confirms)

1. Confirm which existing key signs releases, and whether the
   registry index uses the same key or a dedicated subkey/key.
   Record the decision; do not assume.
2. Confirm the full 40-hex fingerprint out of band and record it
   as `<CONFIRMED_FINGERPRINT>` in the places listed under
   "Pinning" below. Check expiry and revocation status first:
   `gpg --list-keys --with-fingerprint <key-id>` (public listing
   only; never export or paste secret material).
3. Export the public key for publication:
   `gpg --armor --export <CONFIRMED_FINGERPRINT> > zepa-registry-signing-key.asc`
   and publish it in the registry repo (and link it from the docs
   site) so users can verify manually before the CLI verifier lands.

## Sign and publish (every index change)

```sh
# 1. Build/refresh the index exactly as it will be served.
# 2. Record its checksum for the commit message / release note.
sha256sum index.json

# 3. Detached armored signature over those exact bytes.
gpg --armor --detach-sign \
  --local-user <CONFIRMED_FINGERPRINT> \
  --output index.json.asc index.json

# 4. Verify in a clean keyring that holds ONLY the public key,
#    so a pass cannot be an artifact of the maintainer keyring.
export GNUPGHOME="$(mktemp -d)"; chmod 700 "$GNUPGHOME"
gpg --import zepa-registry-signing-key.asc
gpg --status-fd=1 --verify index.json.asc index.json
# Require a VALIDSIG line whose fingerprint is exactly
# <CONFIRMED_FINGERPRINT>. Any other signer, an expired/revoked
# key warning, or a missing VALIDSIG stops the publish.
unset GNUPGHOME

# 5. Negative test: a one-byte change must fail verification.
cp index.json /tmp/index-tampered.json && printf ' ' >> /tmp/index-tampered.json
gpg --verify index.json.asc /tmp/index-tampered.json   # must FAIL

# 6. Commit index.json + index.json.asc together, push, then
#    re-fetch both from the live Pages URL and repeat step 4 on
#    the served bytes (Pages/CDN must not transform them).
```

## Registry-repo CI gate (add with the first signature)

The `zepa-packages` validate workflow should fail when:

- `index.json` changed but `index.json.asc` does not verify
  against it with the published public key;
- the `VALIDSIG` fingerprint is not `<CONFIRMED_FINGERPRINT>`;
- `index.json.asc` is missing, malformed armor, or oversized
  (the CLI already fails closed on malformed armor).

CI only ever holds the public key. If CI cannot verify, the index
change does not merge.

## Pinning and rollout order

1. **Sign first.** Publish `index.json.asc` + public key while the
   CLI still reports `unverified` with a warning. This is safe:
   checksum-only users are unaffected, malformed armor already
   fails closed.
2. **Document the pin.** Once confirmed, publish
   `<CONFIRMED_FINGERPRINT>` in this runbook, the signing docs
   (EN/MM), the docs site, and the registry repo README, and tell
   users they may set
   `ZEPA_REGISTRY_SIGNING_FINGERPRINT=<CONFIRMED_FINGERPRINT>`.
   Until a verifier lands the CLI reports the pin as unchecked;
   say so plainly.
3. **Verifier release.** Add the OpenPGP verifier behind the
   existing `IndexSignatureVerifier` seam only after the owner
   dependency review (crate choice, maintenance/audit history,
   binary size, MSRV, license). Fixture tests required before
   claiming `verified`: throwaway test key valid signature,
   tampered index, wrong key vs pin, expired key, revoked key,
   malformed armor (already covered), and a signature made by a
   subkey (pin compares the primary fingerprint the verifier
   reports — decide and document which).
4. **Bake the pin** into the binary in the same release that first
   verifies, so `verified` always means "signed by the pinned
   maintainer key", not "signed by anyone".
5. **Fail-closed by default** only after at least one release
   cycle of verify-with-warning in the wild, and announce it in
   release notes + Discussion first. `--require-signature` /
   `ZEPA_REGISTRY_REQUIRE_SIGNATURE=1` is the opt-in until then.

## Rotation and revocation

- Planned rotation: publish the new public key and fingerprint
  alongside the old, sign with the new key, keep both fingerprints
  documented for one release cycle, then remove the old. The CLI
  pin is a single fingerprint today; a rotation that must overlap
  in the binary needs a pin-allowlist change first — do not
  improvise it during an incident.
- Suspected compromise: revoke the key, publish the revocation,
  remove/replace `index.json.asc`, and tell users to treat the
  index as checksum-only (or stop using the registry) until a new
  signed index and a CLI release with the new pin ship. Never
  quietly re-sign with a new key and call it the same trust root.
- Expiry: calendar the key expiry; an expired key must fail
  verification, so renew/replace before it lapses, not after
  users start seeing fail-closed errors.

## What "done" looks like

- Live `index.json.asc` verifies in a clean public-key-only
  keyring against the served `index.json`, `VALIDSIG` =
  `<CONFIRMED_FINGERPRINT>` (replaced by the confirmed value).
- Registry CI enforces the same check on every index change.
- Docs (EN/MM), docs site, and registry README show the same
  fingerprint; no surface still says "signing pending" once the
  verifier release ships, and no surface says "verified" before it.
