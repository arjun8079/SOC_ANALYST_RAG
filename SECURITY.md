# Security Policy

## Supported versions

This project does not currently publish a release support matrix. Until one is
available, report vulnerabilities against the current source.

## Reporting a vulnerability

Do not report security vulnerabilities in a public issue. Use GitHub's private
vulnerability reporting feature if it is enabled for this repository. Otherwise,
contact the repository owner privately through GitHub before disclosing details.

Include the affected component, steps to reproduce, and potential impact. Redact
API keys, credentials, and real security logs from reports.

## Handling credentials

Keep API keys in a local `.env` file and never commit that file. If a credential
is exposed, revoke or rotate it immediately and remove it from affected
repository history where possible.
