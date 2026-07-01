# Orvion Backend — Deployment Guide
**For: Frontend developer deploying the backend to production**

This is a Python (FastAPI) backend. You do not need to understand the Python code — just follow these steps in order. The backend needs three external services before it can run: **MongoDB** (database), **Redis** (cache), and a **hosting platform**.

---

## What You're Deploying

| Thing | What it is |
|---|---|
| FastAPI app | The backend server — handles all API calls from the frontend |
| MongoDB Atlas | Cloud database — stores users, progress, lessons, etc. |
| Redis | Cache — speeds up responses; the app still works if Redis is unavailable |
| Gemini API | AI recommendations — you need a free API key |

---

## Step 1 — Set Up MongoDB Atlas (Free)

1. Go to **https://cloud.mongodb.com** and create a free account (or log in).
2. Click **"Build a Database"** → choose **Free (M0)** tier → pick any region close to your users.
3. Set a **username and password** — write them down, you'll need them in Step 4.
4. When asked about IP access, click **"Allow Access from Anywhere"** (`0.0.0.0/0`) — this lets the hosting platform connect.
5. Once created, click **"Connect"** → **"Drivers"** → copy the connection string. It looks like:
   ```
   mongodb+srv://youruser:yourpassword@cluster0.xxxxx.mongodb.net/?retryWrites=true&w=majority
   ```
   This is your **`MONGO_URL`**.

---

## Step 2 — Set Up Redis (Free via Upstash)

1. Go to **https://upstash.com** and create a free account.
2. Click **"Create Database"** → name it `orvion-cache` → pick the closest region → click Create.
3. On the database page, scroll to **"Connect"** → copy the **Redis URL**. It looks like:
   ```
   redis://default:PASSWORD@redis-xxxxx.upstash.io:6379
   ```
   This is your **`REDIS_URL`** (also used for `CELERY_BROKER_URL` and `CELERY_RESULT_BACKEND`).

---

## Step 3 — Get a Gemini API Key (Free)

1. Go to **https://aistudio.google.com/app/apikey**.
2. Click **"Create API Key"** → copy it.
   This is your **`GEMINI_API_KEY`**.

---

## Step 4 — Deploy on Render (Recommended)

### 4a. Push the code to GitHub

1. Create a new **private** repository on GitHub (e.g. `orvion-backend`).
2. In your terminal, inside the `orvion-backend` folder:
   ```bash
   git init
   git add .
   git commit -m "initial backend deploy"
   git branch -M main
   git remote add origin https://github.com/YOUR_USERNAME/orvion-backend.git
   git push -u origin main
   ```

### 4b. Create the Render service

1. Go to **https://render.com** and sign in (use GitHub login for easy repo access).
2. Click **"New +"** → **"Web Service"**.
3. Connect your GitHub repo → select `orvion-backend`.
4. Render auto-detects settings. Confirm:
   - **Runtime:** Python
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
5. Set the **Instance Type** to **Free** (or Starter for production).
6. Click **"Advanced"** → **"Add Environment Variables"** — add every variable from the table below.

### 4c. Environment Variables to Set in Render Dashboard

Add these one by one in the Render **Environment** tab:

| Variable | Value |
|---|---|
| `ENV` | `production` |
| `SECRET_KEY` | Generate one: run `python -c "import secrets; print(secrets.token_hex(32))"` in any terminal |
| `MONGO_URL` | Your MongoDB Atlas connection string from Step 1 |
| `MONGO_DB_NAME` | `orvion_db` |
| `REDIS_URL` | Your Upstash Redis URL from Step 2 |
| `CELERY_BROKER_URL` | Same as `REDIS_URL` |
| `CELERY_RESULT_BACKEND` | Same as `REDIS_URL` |
| `LLM_PROVIDER` | `gemini` |
| `GEMINI_API_KEY` | Your Gemini key from Step 3 |
| `GEMINI_MODEL` | `gemini-2.5-flash` |
| `ALLOWED_ORIGINS` | Your frontend URL, e.g. `https://orvion.vercel.app` (no trailing slash) |
| `FORCE_HTTPS` | `true` |
| `CACHE_ENABLED` | `true` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` |
| `LLM_MAX_TOKENS` | `8192` |
| `LLM_TEMPERATURE` | `0.3` |
| `AUTH_RATE_LIMIT` | `10/minute` |

7. Click **"Create Web Service"**. Render will install dependencies and start the server. Wait for it to show **"Live"** (usually 2–4 minutes).

---

## Step 5 — Verify It's Working

Once deployed, your backend URL will look like:
```
https://orvion-backend.onrender.com
```

Open these URLs in your browser to confirm:

| URL | Expected response |
|---|---|
| `https://YOUR-URL.onrender.com/health` | `{"status":"ok","redis":"connected","mongodb":"connected"}` |
| `https://YOUR-URL.onrender.com/docs` | Interactive API documentation page |

If `redis` shows `disconnected` but `mongodb` shows `connected`, the app still works — Redis is optional for caching.

---

## Step 6 — Connect the Frontend

In the **frontend** project (Next.js), the environment variable that points to this backend is:

```
NEXT_PUBLIC_API_URL=https://YOUR-BACKEND-URL.onrender.com
```

Update this in your frontend hosting platform (Vercel, Netlify, etc.) or in the `.env` file.

---

## Step 7 — Update CORS (Important)

After you have the live frontend URL (e.g. `https://orvion.vercel.app`), go back to Render → Environment → update `ALLOWED_ORIGINS` to match exactly. If you have multiple domains:

```
ALLOWED_ORIGINS=https://orvion.vercel.app,https://orvion.com
```

---

## Troubleshooting

**App shows "Application error" or won't start**
→ Check the **Logs** tab in Render. The most common causes are:
- A missing environment variable (the log will say which one)
- Wrong `MONGO_URL` format (must start with `mongodb+srv://`)
- MongoDB Atlas IP not set to allow all IPs (`0.0.0.0/0`)

**`/health` shows `mongodb: disconnected`**
→ Your `MONGO_URL` is wrong or MongoDB Atlas is blocking the IP. Re-check Step 1 step 4 (allow all IPs).

**Frontend gets CORS errors**
→ `ALLOWED_ORIGINS` does not exactly match the frontend URL. Make sure there's no trailing slash and the protocol is `https://`.

**API returns 401 Unauthorized**
→ The JWT token from login is not being sent correctly by the frontend. The `Authorization: Bearer <token>` header must be included on all protected requests.

**Recommendations don't load**
→ Check that `GEMINI_API_KEY` is set correctly and the key is valid at https://aistudio.google.com.

---

## File Structure Reference

```
orvion-backend/
├── app/
│   ├── main.py              ← App entry point, all middleware registered here
│   ├── api/                 ← Route handlers (auth, dashboard, lessons, etc.)
│   ├── core/                ← Config, database connections, security
│   ├── middleware/          ← Request logging
│   ├── repositories/        ← Database queries
│   ├── schema/              ← Request/response data models
│   ├── services/            ← Business logic, LLM calls
│   └── tasks/               ← Background/scheduled tasks
├── requirements.txt         ← Python dependencies
├── Procfile                 ← Start command for hosting platforms
├── render.yaml              ← Render deployment config
└── .env.example             ← Template for all environment variables
```

---

## API Endpoints Reference

| Method | Path | What it does |
|---|---|---|
| POST | `/auth/register` | Create new user account |
| POST | `/auth/login` | Login — returns JWT token |
| GET | `/auth/me` | Get current user profile |
| GET | `/dashboard` | Main dashboard stats |
| GET | `/progress` | User learning progress |
| POST | `/progress/complete` | Mark a lesson node complete |
| GET | `/lessons` | All lessons |
| GET | `/tests` | All tests |
| POST | `/tests/{id}/submit` | Submit test answers |
| GET | `/interviews` | Interview history |
| GET | `/projects` | Projects list |
| POST | `/projects/submit` | Submit a project |
| GET | `/badges` | User badges |
| GET | `/notifications` | Notifications |
| POST | `/notifications/read` | Mark notification as read |
| GET | `/recommendations` | AI-generated learning insights |
| POST | `/recommendations/generate` | Regenerate AI insights |
| POST | `/activity` | Log user activity / update streak |
| GET | `/streaks` | Streak data |
| GET | `/leaderboard` | Leaderboard rankings |
| GET | `/health` | Service health check |
| GET | `/docs` | Interactive API docs (Swagger UI) |
