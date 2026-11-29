# Private books repository setup (owner only)

1. Create `syounis212004-sys/Medlog-Books` as **Private**, with an initialized main branch.
2. Create `catalog.json` on main containing exactly `{"version":1,"books":[]}`.
3. Create a Release in the private repository and attach an existing Medlog book ZIP (five-file local format). Do not commit paid books to the public Medlog repository.
4. Obtain the release asset numeric ID (GitHub REST API Get a release / list release assets), ZIP byte size and SHA-256. Each catalog entry:
   ```json
   {"id":"my-book","title":"My book","version":"1.0.0","asset_id":123,"bytes":12345,"sha256":"replace-with-64-lowercase-hex-digits"}
   ```
   The ID must match the internal local book manifest. Every update uses a new asset and updated version/hash. A book ZIP and its unpacked contents are limited to 256 MiB in this initial implementation because the existing importer loads the contents in memory.
5. For each phone create a separate fine-grained GitHub PAT scoped **only** to Medlog-Books, Contents: Read-only (Metadata read implicit). Use an expiration. Enter it only in the app, not in chat or GitHub repository files.
6. In Library > Private cloud library connect. A private-repository check is performed before fetching the catalog and downloading. The token is never forwarded to the GitHub asset redirect host.
7. Downloaded books remain in My books offline even after disconnection. Replacing an existing book requires explicit confirmation; if article identifiers change, notes may no longer match their articles. Back up before replacing.
