# Connecting PriceIQ to Neon DB

## What is Neon?
Neon is a serverless Postgres database — free tier available. It replaces the local
`scraped_data.json` file so your product data persists across server restarts and
is accessible from multiple machines.

---

## Step 1 — Create a free Neon account

1. Go to **https://neon.tech** and sign up (free, no credit card needed)
2. Click **"New Project"**
3. Choose a region close to you (e.g. US East)
4. Name your project (e.g. `priceiq`)
5. Click **Create Project**

---

## Step 2 — Get your connection string

1. In the Neon dashboard, open your project
2. Click **"Connection Details"** (top right)
3. Select **"Node.js"** from the dropdown
4. Copy the connection string — it looks like:
   ```
   postgresql://username:password@ep-cool-name-123456.us-east-2.aws.neon.tech/neondb?sslmode=require
   ```

---

## Step 3 — Set the DATABASE_URL environment variable

### On Mac/Linux (terminal):
```bash
export DATABASE_URL="postgresql://username:password@ep-cool-name-123456.us-east-2.aws.neon.tech/neondb?sslmode=require"
node server.js
```

### On Windows (Command Prompt):
```cmd
set DATABASE_URL=postgresql://username:password@ep-cool-name-123456.us-east-2.aws.neon.tech/neondb?sslmode=require
node server.js
```

### Using a .env file (recommended):
1. Create a file called `.env` in the project folder
2. Add:
   ```
   DATABASE_URL=postgresql://username:password@ep-cool-name-123456.us-east-2.aws.neon.tech/neondb?sslmode=require
   ```
3. Install dotenv: `npm install dotenv`
4. Add to the top of `server.js`: `require('dotenv').config();`

---

## Step 4 — Install the pg package

```bash
npm install
```
(This installs `pg` which is already in package.json)

---

## Step 5 — Start the server

```bash
node server.js
```

You should see:
```
  ✅ Neon DB connected & tables ready
  ✅ PriceIQ server on port 3000
```

---

## What gets stored in Neon?

| Table | Contents |
|---|---|
| `products` | All scraped product data (ASIN, prices, competitors, category, etc.) |
| `scrape_log` | History of every scrape run (ASIN, status, category, timestamps) |

---

## Fallback behaviour

If `DATABASE_URL` is not set, PriceIQ falls back to the local `scraped_data.json` file —
everything still works, data just doesn't persist to the cloud.

---

## Checking the connection in the dashboard

1. Open the dashboard → click **Settings** in the sidebar
2. You'll see a **Neon Database Status** card at the top
3. Click **Refresh Status** to check connectivity and product count

---

## Viewing your data in Neon

In the Neon dashboard → **SQL Editor**, you can run:
```sql
SELECT asin, data->>'name' as name, data->>'price' as price, updated_at
FROM products
ORDER BY updated_at DESC;
```

```sql
SELECT * FROM scrape_log ORDER BY started_at DESC LIMIT 20;
```
