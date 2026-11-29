# Private Cloud Library — approved implementation

Goal: add a personal, authenticated GitHub Private Releases library to Medlog without changing existing ZIP formats or distributing books publicly.

- Authoritative source: medlog.zip; use Graphify query and targeted source inspection first.
- Use separate private repository syounis212004-sys/Medlog-Books, with a user-generated, repository-specific fine-grained PAT (Contents: read) stored on-device only using existing secure storage.
- A public app build must never contain the token, private catalog or book files.
- Private catalog lists stable IDs, version, title, language, size, release asset ID, SHA-256. No arbitrary external download URLs.
- Download via authenticated GitHub API; allow only HTTPS trusted GitHub redirect hosts; never forward Authorization off api.github.com. Support partial download with Range where server supports it; verify size and digest before import.
- Reuse verified current ZIP importer. Preserve local books and do not silently overwrite a conflicting book; verify updates and preserve reading data.
- Add a small private library screen and explicit connection/disconnect controls; follow existing theme and localization.
- Test invalid metadata, unauthorized and missing resources, network interruptions, wrong hashes, duplicate IDs, failed import and preservation of local books.
- Run Flutter analyze and targeted tests before any main merge or signed APK build. Refresh Graphify after source change.
- Repository creation and personal token generation require the owner's GitHub account; never request a token in chat.
