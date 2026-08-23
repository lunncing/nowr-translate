# Security

NoWr-Translate stores model endpoints and API keys in `config.json` next to the program. This file is intentionally excluded from Git.

When reporting a bug:

- remove API keys, authorization headers, private endpoints, and personal wordbook data;
- do not upload `config.json`, `WordBook/`, or exported vocabulary files;
- provide a minimal reproduction using placeholder credentials.

For a private vulnerability report, contact the repository owner through GitHub rather than opening a public issue containing credentials.
