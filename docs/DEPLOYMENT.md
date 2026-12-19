# Deployment

The online version uses free plans only. Create the accounts first: [ACCOUNT_SETUP.md](ACCOUNT_SETUP.md).

| Part | Where | Why |
|---|---|---|
| Web app (Next.js) | Vercel | Already signed in on the owner's computer |
| API and research jobs (FastAPI) | Render, free instance, Singapore | Analyses take minutes, which serverless functions cut off |
| Sign-in, database, private files | Supabase | One project for all three. Check the deployed project's region in Supabase settings |
| Search vectors and language models | Cloudflare Workers AI | The API server has 512 MB of memory, too little for BGE-M3 |
| Legal corpus | GitHub release | Downloaded and checked when the API is built |

## Order of work

1. **Corpus.** Publish the `.xz` file named in `apps/api/corpus-manifest.json` as a GitHub release asset. See [LEGAL_CORPUS.md](LEGAL_CORPUS.md).
2. **API.** In Render choose **New > Blueprint** and this repository (a public Git URL works if Render's GitHub link is a different account). `render.yaml` holds the settings; Render asks for the values marked "you" below. The build installs `requirements-server.txt` and downloads the corpus. Database tables and the private file bucket are created on the first start.
3. **Web app.** In Vercel import the repository with **Root Directory** `apps/web`, and set the four public variables below before the first build.
4. **Connect them.** Put the web address in `SWANEETI_CORS_ORIGINS` on Render. In Supabase, under **Authentication > URL Configuration**, set it as the Site URL and add `<web address>/**` to the redirect URLs. In Google Cloud add it to the authorised JavaScript origins.
5. **Check.** `<API address>/health/runtime` must show `live-cloudflare` and the corpus counts. Then sign in and run one made-up case.

The blueprint auto-deploys commits to `main`. Vercel's production project also tracks `main`. The API budgets five seconds for Uvicorn requests, fifteen seconds for running analyses, and up to eight seconds for interruption writes. When a process dies before it can write those outcomes, the next worker recovers the runs after their leases expire. The last validated checkpoints remain available.

## Variables

### API (private, set in Render)

| Variable | Value | From |
|---|---|---|
| `SWANEETI_ENV` | `production`. The server then refuses to start without sign-in, a database and exact web origins | file |
| `LEGAL_AGENT_PROVIDER`, `LEGAL_EMBEDDING_PROFILE` | `cloudflare` | file |
| `SUPABASE_URL` | project address | you |
| `SUPABASE_SECRET_KEY` | secret key, for files and account deletion | you |
| `DATABASE_URL` | session pooler connection string | you |
| `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN` | Workers AI | you |
| `SWANEETI_CORS_ORIGINS` | web address, without a final `/` | you |
| `SWANEETI_ALLOWED_EMAILS` | people who may sign in. Empty lets everybody in | you |
| `MAX_UPLOAD_MB`, `MAX_CASES_PER_USER`, `ANALYSES_PER_USER_PER_DAY`, `ANALYSES_PER_DAY`, `MESSAGES_PER_USER_PER_DAY`, `UPLOADS_PER_USER_PER_DAY`, `MAX_RUNNING_ANALYSES` | limits | file |
| `SHUTDOWN_GRACE_SECONDS` | `15`, within the 30-second shutdown budget | file |

`SWANEETI_PHONE_SIGN_IN` stays unset until a text message provider is paid for and tested.

### Web app (public, set in Vercel, fixed when the app is built)

| Variable | Value |
|---|---|
| `NEXT_PUBLIC_API_BASE_URL` | address of the API |
| `NEXT_PUBLIC_SUPABASE_URL` | project address |
| `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` | publishable key |
| `NEXT_PUBLIC_MAX_UPLOAD_MB` | `10`, the same as the API |

### Kept by a provider

The Google client secret is stored in Supabase only. The Supabase database password is part of `DATABASE_URL` only.

## Free plan limits

| Plan | Limit | What people see |
|---|---|---|
| Render | Sleeps after 15 minutes without requests; about a minute to wake. 750 hours a month | The first visit waits. An analysis stops after 10 minutes at the latest, so it ends before the server sleeps, even when the page is closed |
| Supabase | 500 MB database, 1 GB files, pauses after about a week without use | The owner resumes the project in the dashboard |
| Cloudflare | 10,000 neurons a day, reset at 05:30 India time | Analyses say that today's free allowance is used. Nothing is billed |
| Vercel | Hobby plan, for personal, non-commercial use | |

No card is stored with any of these, so going over a limit stops the service and does not cost money.

### Keeping the API awake

`.github/workflows/keep-api-awake.yml` asks for `/health` every 10 minutes. GitHub starts scheduled runs late or skips them, so it is not enough alone. Supabase can do the same from the database, on the free plan. Run this once in the Supabase SQL editor:

```sql
create extension if not exists pg_net;
create extension if not exists pg_cron;
select cron.schedule('keep-swa-neeti-api-awake', '*/10 * * * *', $$select net.http_get(url := 'https://swa-neeti-api.onrender.com/health', timeout_milliseconds := 60000)$$);
```

Recent answers are in `net._http_response`; `status_code` should be 200. To turn it off, run `select cron.unschedule('keep-swa-neeti-api-awake');`.

Both together still keep only one service awake: up to 744 of Render's 750 free hours a month. Turn both off before adding a second free Render service. If the server does sleep, the pages keep trying for up to 4 minutes.

## Backups

Supabase's free plan has no backups that can be restored, so make one before every change to the database. PostgreSQL's `pg_dump` (version 17 or newer) is needed. The file contains people's private cases: keep it encrypted, off shared drives, and delete it when it is replaced.

```powershell
pg_dump "<session pooler connection string>" --schema=swaneeti --format=custom --no-owner --file=swaneeti.dump
```

To restore into an empty project, run this, then start the API once so later migrations apply:

```powershell
pg_restore --dbname="<connection string of the new project>" --no-owner swaneeti.dump
```

Uploaded files are not in that dump. Copy the `case-documents` bucket with the Supabase dashboard. A person's id comes from Supabase sign-in, so cases restored into a different project are only reachable if its users are moved too.

Accounts that are deleted are also in older backups. After a restore, delete them again: the ids of the last 30 days are in `swaneeti.deleted_accounts`, so never restore a dump older than that.

## Files without a case

Deleting a document, case or account deletes the stored files first and the records afterwards. If the file store fails, the records stay and the person is asked to try again. A file can only be left behind when the server stops between saving a file and recording it. This lists such files, in the Supabase SQL editor:

```sql
SELECT name, created_at FROM storage.objects
WHERE bucket_id = 'case-documents'
  AND split_part(name, '/', 2) NOT IN (SELECT case_id::text FROM swaneeti.cases);
```

Delete them in the dashboard under **Storage**, not with SQL, which would leave the file itself in place.

## Going back

- **API**: in Render open **Events** and choose **Rollback** on an earlier deployment. Database migrations only add to the schema.
- **Web app**: in Vercel promote an earlier deployment.
- **Corpus**: each version has its own file and manifest, so an earlier API version downloads the corpus it was made for.

Check the Render deployment commit under `/health/runtime` and the Vercel deployment's Git source commit after switching either service. Recheck the corpus and sign in with a synthetic test case. The analysis lease migration only adds columns and indexes. A rollback to a pre-lease API brings back that release's restart behavior, so prefer to roll back when no research jobs are active.

## Opening it to everybody

The live site has been open to every Google account since 18 December 2026: `SWANEETI_ALLOWED_EMAILS` is unset on Render, and the Google sign-in app is published (In production) rather than in Testing. To go back to an invite list, set `SWANEETI_ALLOWED_EMAILS` on Render to the allowed addresses, separated by commas, and redeploy. The per-user and daily limits above keep usage within the free plans.
