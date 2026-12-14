# Security

## Reporting a problem

Please do not describe a vulnerability in a public issue. Contact the repository owner privately, through their GitHub profile. Only the newest version is supported.

## What is sent to AI providers

Analysis sends the case description, your answers and short passages of uploaded documents to a hosted model. It is not confidential and not legally privileged. Do not enter client information, identity numbers or other sensitive details.

- On your own computer the models are NVIDIA Build's free endpoints, which are for testing.
- Online they are models on Cloudflare Workers AI. Search questions are also sent there to be turned into vectors.

## How cases are kept apart online

- Every private request needs an access token from Supabase. Its signature, issuer, audience and expiry are checked on the server. A user id sent by the browser is never used.
- Each database query runs as that person, with PostgreSQL row level security as a second barrier. Another person's case answers "not found".
- Uploaded files are in a private bucket and only pass through the API, after the owner is checked. The server refuses to start if the bucket is public.
- The server refuses to start in production without sign-in, a database and an exact list of web addresses.
- Case text, documents and sign-in codes are not written to logs.

## Uploads

PDF, .txt and .md files only. Type, signature, size and name are checked. Document text is treated as evidence, never as instructions to the model.

## Secrets

Keys belong in `apps/api/.env`, `apps/api/.env.online` or the hosting dashboards, never in Git. Example files hold names only. See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for the list.

## Example data

Cases in this repository are invented.
