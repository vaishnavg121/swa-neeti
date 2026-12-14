# Account setup for the online deployment

Four free accounts are needed. None of them needs a paid plan. Do the parts in any order, except
that Google sign-in (part 2) needs the Supabase project from part 1.

**Never paste a key into chat.** Every value below goes into one new local file that git ignores: `apps\api\.env.online`. It has these lines; create it if it is missing, then fill in the right-hand sides:

```
SUPABASE_URL=
SUPABASE_SECRET_KEY=
DATABASE_URL=
NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY=
CLOUDFLARE_ACCOUNT_ID=
CLOUDFLARE_API_TOKEN=
```

It is separate from `apps\api\.env` on purpose: with these values in `.env`, the app on your own computer would ask for a sign-in and stop showing your local cases. The hosting dashboards get the same values when the services are deployed.

## 1. Supabase: accounts, database and private document storage

| | |
|---|---|
| Why | Sign-in, the case database, and the private bucket for uploaded evidence |
| Cost | Free plan: 500 MB database, 1 GB files, 50,000 monthly users, 5 GB egress |
| Card | Not asked for on the free plan. If a card is requested, stop and tell me |
| Surprise cost | None on the free plan. A free project is paused after about a week without use and can be resumed |

1. Open <https://supabase.com/dashboard> and sign in with GitHub.
2. **New project**. Name `swa-neeti`, plan **Free**, region **Singapore (ap-southeast-1)**, next to the free backend server, which is not offered in India. Generate a database password and keep it in your password manager.
3. **Project Settings > API Keys** and **Project Settings > Data API**. Copy:
   - Project URL to `SUPABASE_URL`
   - Publishable key (`sb_publishable_...`) to `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`
   - Secret key (`sb_secret_...`) to `SUPABASE_SECRET_KEY`. This one is private
4. Press **Connect** at the top of the project, choose **Session pooler**, and copy the connection string to `DATABASE_URL`, with your database password in place of `[YOUR-PASSWORD]`.
5. **Authentication > Sign In / Providers**: switch **Email** off. The app signs people in with Google only, and an open email sign-up would let anybody create an account.

Checked afterwards: the database answers, migrations apply, and the storage bucket is private.

## 2. Google Cloud: "Continue with Google"

| | |
|---|---|
| Why | Google only allows sign-in through a registered OAuth client |
| Cost | Free. No billing account is needed for an OAuth client |
| Card | Skip any "start free trial" offer; it is not needed |

1. Open <https://console.cloud.google.com/projectcreate> and create the project `swa-neeti`.
2. Open <https://console.cloud.google.com/auth/overview>, press **Get started**. App name `Swa.Neeti`, your email as support and contact, audience **External**.
3. **Data access**: only `openid`, `userinfo.email` and `userinfo.profile`. These need no Google review.
4. **Clients > Create client > Web application**:
   - Authorised JavaScript origins: `http://localhost:3000`
   - Authorised redirect URI: `https://<your-project-ref>.supabase.co/auth/v1/callback`, shown in Supabase under **Authentication > Sign In / Providers > Google**
5. In that same Supabase page, enable Google and paste the **Client ID** and **Client secret** there. They are not needed anywhere else.
6. In Supabase, **Authentication > URL Configuration**: Site URL `http://localhost:3000`, and add `http://localhost:3000/**` to Redirect URLs. The production address is added once the site has one.
7. While the Google app is in **Testing**, only the test users you list can sign in. Add your own address under **Audience**.

Checked afterwards: a real Google sign-in, sign-out and return to the same cases.

## 3. Cloudflare: BGE-M3 embeddings, and a production-permitted language model

| | |
|---|---|
| Why | A free server has too little memory for BGE-M3. Cloudflare hosts the same model. It can also run the language model |
| Cost | 10,000 "neurons" a day free |
| Card | Not needed on the free plan. Do not enable "Workers Paid" |
| Surprise cost | None: on the free plan requests fail once the daily allowance is used |

1. Open <https://dash.cloudflare.com/sign-up> and create an account. No domain is needed.
2. Open **AI > Workers AI > Use REST API**.
3. Copy the **Account ID** to `CLOUDFLARE_ACCOUNT_ID`.
4. Press **Create a Workers AI API token**, keep the preset permissions, and copy it to `CLOUDFLARE_API_TOKEN`.

Checked afterwards: Cloudflare's vectors are compared with the local BGE-M3 vectors before they are used.

## 4. Render: the backend

| | |
|---|---|
| Why | Runs the FastAPI backend and its background research jobs |
| Cost | Free instance: 512 MB memory, 0.1 CPU, 750 hours a month |
| Card | Render's documentation treats a card as optional. If it insists on one, stop and tell me |
| Surprise cost | None without a card: services are suspended instead of billed |
| Limits | Sleeps after 15 minutes without visits; the next visit waits about a minute |

1. Open <https://dashboard.render.com/register> and sign up with GitHub.
2. Give Render access to the `swa-neeti` repository only.
3. Stop there. The service is created from a file in the repository.

## Not needed

- **Vercel**: the CLI on this computer is already signed in.
- **SMS**: text messages to Indian numbers cost money per message and need DLT sender registration, so phone sign-in stays switched off until you decide to pay for it.
