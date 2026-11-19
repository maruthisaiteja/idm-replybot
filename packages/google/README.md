# ReplyPilot - Google Package

Shared package for Google Business Profile (GBP) API interactions and Pub/Sub webhook payload decoding.

## Features
- GBP review fetching, reply creation/updates, and reply deletion.
- Pub/Sub notification payload parser and verifier.
- Built-in Mock GBP provider (`GOOGLE_PROVIDER=mock`) for offline testing and local development.
- OAuth token refresh and AES-256-GCM encryption helpers.
