# Privacy boundary

The community edition is generated from a separate source tree. Its embedded seed and examples contain exactly three fictional projects, six fictional tasks, and one fictional decision. The screenshots were made from the isolated demonstration fixture, not a personal workspace.

- No authentic personal task, recruitment record, chat, account data, token, or private repository path is packaged.
- The repository field is blank on first launch. The desktop app uses a distinct local configuration directory and credential file.
- All tests use fictional credentials and mock HTTP responses; requests outside the mock are blocked.
- A real workspace is stored only in the user's separate local data and optional private GitHub repository. The source repository is not a data repository.
- Tokens are not included in the app source, exported JSON, or demonstration assets.
- Before committing changes, inspect tracked files and screenshots; never commit a real `taskdesk/workspace.json` or local credential/cache files. The supplied sample is deliberately under `examples/`.

The app is local-first rather than end-to-end encrypted. Treat any exported workspace as potentially sensitive.
