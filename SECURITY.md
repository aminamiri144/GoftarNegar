# Security Policy

## Supported versions

| Version | Supported |
| --- | --- |
| 1.x | Yes |

## Reporting a vulnerability

Please **do not** open a public issue for security problems. Report them
privately through GitHub's [Security Advisories](../../security/advisories/new)
("Report a vulnerability" in the repository's **Security** tab). Include:

- a description of the issue and its impact,
- steps to reproduce,
- affected version and Windows version.

We will acknowledge receipt and work on a fix. Please allow reasonable time
before any public disclosure.

## Security model

- API keys are stored in **Windows Credential Manager**, never in JSON or logs.
- The app sends audio only to the provider the user configures.
- Failed recordings are stored locally under the user's profile and pruned after
  at most 72 hours; they can be deleted from the Help & about page of Settings.
- No analytics, telemetry, or third-party tracking is included.
- In-app updates are downloaded only over HTTPS from this repository's GitHub
  Releases and the installer is launched only from the local app.
