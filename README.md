# 🤖 AutoAgent – Automated Full-Agent Workflow

**Set it up once from your phone. Let it earn for you every month.**

AutoAgent is a fully automated, self-healing business workflow that:

| Step | What it does |
|------|-------------|
| 🔍 **Lead Collection** | Scrapes business directories daily for fresh leads |
| 🌐 **Site Generation** | Instantly generates a personalised demo website per lead |
| 📧 **Email Outreach** | Sends branded outreach emails and monitors replies |
| 📊 **Conversion Tracker** | Logs every activity; measures progress toward your `$20,000/month` target |
| 📱 **Mobile Dashboard** | Real-time web dashboard + REST API, accessible from any phone browser |
| ⚙️ **Orchestrator** | Schedules, retries, and chains all steps automatically |
| 🛡️ **Self-Healing** | Alerts you by email if any step fails; auto-retries 3× before escalating |

---

## Table of Contents

1. [Quick Start (Phone Setup)](#-quick-start-phone-setup)
2. [Manual / VPS Setup](#-manual--vps-setup)
3. [Docker Compose Setup](#-docker-compose-setup)
4. [Configuration Reference](#-configuration-reference)
5. [Mobile Dashboard Guide](#-mobile-dashboard-guide)
6. [API Reference](#-api-reference)
7. [Workflow Schedule](#-workflow-schedule)
8. [Self-Healing & Alerts](#-self-healing--alerts)
9. [Troubleshooting](#-troubleshooting)
10. [Project Structure](#-project-structure)

---

## 📱 Quick Start (Phone Setup)

Everything below can be done entirely from your phone browser or a mobile SSH app like [Termius](https://termius.com/) or [JuiceSSH](https://juicessh.com/).

### Step 1 – Get a Server (Free Options)

| Provider | Free Tier | Notes |
|----------|-----------|-------|
| [Render.com](https://render.com) | 750 hrs/month | Easiest; deploy via GitHub |
| [Railway.app](https://railway.app) | $5 free credits | One-click deploy |
| [Oracle Cloud](https://oracle.com/cloud/free/) | Always Free VM | Best for 24/7 |
| Your own VPS | Any | Use deploy.sh |

### Step 2 – Clone the Repo

```bash
git clone https://github.com/Joy123123123/Automated-work.git
cd Automated-work
```

### Step 3 – Configure Environment

```bash
cp .env.example .env
nano .env          # or: vi .env
```

Fill in **only these critical fields** to get started:

```env
SMTP_USER=your_gmail@gmail.com
SMTP_PASSWORD=xxxx_xxxx_xxxx_xxxx   # Gmail App Password
ALERT_EMAIL=your_gmail@gmail.com
BUSINESS_NAME=My Agency
BUSINESS_URL=https://myagency.com
```

> **Gmail App Password setup (phone-friendly):**
> 1. Open `myaccount.google.com` on your phone
> 2. Security → 2-Step Verification → App Passwords
> 3. Select "Mail" → Generate → copy the 16-char password

### Step 4 – One-Tap Deploy

```bash
bash deploy.sh
```

This script auto-detects Docker (if installed) or falls back to running with Python directly.

### Step 5 – Open Dashboard on Your Phone

```
http://YOUR_SERVER_IP:8000
```

That's it. The workflow runs automatically on schedule from this point forward.

---

## 🖥️ Manual / VPS Setup

```bash
# 1. Install dependencies
pip3 install -r requirements.txt

# 2. Configure
cp .env.example .env && nano .env

# 3. Start (runs scheduler + dashboard)
uvicorn app.main:app --host 0.0.0.0 --port 8000

# 4. (Optional) run as background service
nohup uvicorn app.main:app --host 0.0.0.0 --port 8000 > data/autoagent.log 2>&1 &
echo $! > data/autoagent.pid

# Stop:
kill $(cat data/autoagent.pid)

# Logs:
tail -f data/autoagent.log
```

---

## 🐳 Docker Compose Setup

```bash
cp .env.example .env
nano .env           # fill in credentials

docker compose up -d --build

# View logs
docker compose logs -f

# Stop
docker compose down
```

The container auto-restarts on failure and exposes port `8000`.

---

## ⚙️ Configuration Reference

All settings live in `.env` (copy from `.env.example`).

| Variable | Default | Description |
|----------|---------|-------------|
| `SMTP_HOST` | `smtp.gmail.com` | SMTP server |
| `SMTP_PORT` | `587` | SMTP port (TLS) |
| `SMTP_USER` | *(required)* | Your Gmail address |
| `SMTP_PASSWORD` | *(required)* | Gmail App Password |
| `FROM_EMAIL` | same as SMTP_USER | Sender email |
| `FROM_NAME` | `AutoAgent` | Sender display name |
| `ALERT_EMAIL` | same as SMTP_USER | Where to send alerts/reports |
| `MONTHLY_TARGET` | `20000` | Revenue target in USD |
| `BUSINESS_NAME` | `AutoAgent Business` | Your agency name |
| `BUSINESS_URL` | `https://example.com` | Your agency website |
| `LEAD_SOURCES` | YellowPages NY | Comma-separated scrape URLs |
| `API_PORT` | `8000` | Dashboard port |
| `SECRET_KEY` | *(change this!)* | Internal security key |
| `LEAD_COLLECT_HOUR` | `8` | UTC hour for daily collection |
| `EMAIL_SEND_HOUR` | `9` | UTC hour for email sends |
| `REPORT_DAY` | `1` | Day of month for monthly report |

### Adding Custom Lead Sources

Set `LEAD_SOURCES` to a comma-separated list of URLs. For generic websites with `mailto:` links, the scraper extracts them automatically. For YellowPages, use the full search URL:

```env
LEAD_SOURCES=https://www.yellowpages.com/search?search_terms=web+design&geo_location_terms=Chicago,https://www.yelp.com/search?find_desc=digital+marketing&find_loc=New+York
```

---

## 📱 Mobile Dashboard Guide

Open `http://YOUR_SERVER_IP:8000` in any phone browser.

### Dashboard Sections

**KPI Cards (top row)**
- 💰 Revenue — actual vs. monthly target with progress bar
- 👥 Leads — total leads collected
- 📧 Emails Sent — emails sent this month
- ✅ Conversions — closed deals this month

**Quick Actions**
- ▶ **Run Lead Collection** — triggers full workflow immediately (collect → generate sites → send emails)
- 📬 **Check Replies** — polls inbox for new replies from leads
- 📊 **Send Monthly Report** — emails yourself a full performance report
- 🔌 **API Docs** — opens the interactive Swagger API

**Recent Leads Table**
- Shows last 10 leads with name, email, phone, status badge, and collection date

### Status Badges

| Badge | Meaning |
|-------|---------|
| 🔵 `new` | Just collected, not yet contacted |
| 🔷 `contacted` | Outreach email sent |
| 🟢 `replied` | Lead replied to your email |
| ✅ `converted` | Deal closed |

---

## 🔌 API Reference

Full interactive docs: `http://YOUR_SERVER_IP:8000/docs`

### Key Endpoints

```
GET  /api/status              — Overall system health + monthly summary
GET  /api/leads               — List all leads (filter by ?status=new)
PATCH /api/leads/{id}         — Update lead status/notes/amount
GET  /api/tracker             — All tracked events
GET  /api/report              — Monthly performance summary
POST /api/trigger/collect     — Manually run lead collection
POST /api/trigger/replies     — Manually check email replies
POST /api/trigger/report      — Manually send monthly report
```

### Example: Mark a Lead as Converted

```bash
curl -X PATCH http://YOUR_SERVER_IP:8000/api/leads/abc123 \
  -H "Content-Type: application/json" \
  -d '{"status": "converted", "amount": 1500, "notes": "Signed 3-month contract"}'
```

### Example: Get Monthly Summary

```bash
curl http://YOUR_SERVER_IP:8000/api/report
```

Response:
```json
{
  "year": 2024,
  "month": 4,
  "emails_sent": 47,
  "replies": 8,
  "conversions": 3,
  "revenue": 4500.0,
  "monthly_target": 20000.0,
  "target_pct": 22.5
}
```

---

## 🗓️ Workflow Schedule

| Time (UTC) | Job |
|------------|-----|
| Daily @ 08:00 | Lead collection + site generation + email outreach |
| Every 2 hours | Inbox reply check (IMAP polling) |
| Monthly day 1 @ 07:00 | Performance report emailed to `ALERT_EMAIL` |

Change timing in `.env`:
```env
LEAD_COLLECT_HOUR=8
LEAD_COLLECT_MINUTE=0
REPORT_DAY=1
```

---

## 🛡️ Self-Healing & Alerts

Every workflow step is wrapped with automatic retry logic:

1. Step runs → **fails** → wait → retry (up to 3×)
2. If all retries fail → **alert email** sent to `ALERT_EMAIL`
3. The rest of the workflow continues for other steps

You receive an email like:

> **Subject:** `[AutoAgent] ⚠️ Step Failed: email_outreach`
> 
> Step 'email_outreach' failed after 3 attempts.
> Last error: SMTPAuthenticationError ...

**Common causes & fixes:**

| Alert | Fix |
|-------|-----|
| `email_outreach` failed | Check `SMTP_PASSWORD` (use App Password, not account password) |
| `lead_collection` failed | Check `LEAD_SOURCES` URLs; site may have changed |
| `reply_check` failed | Enable IMAP in Gmail Settings → Forwarding and POP/IMAP |
| `site_generation` failed | Check templates directory exists |

---

## 🔧 Troubleshooting

### Dashboard not loading
```bash
# Check process
ps aux | grep uvicorn

# Check logs
tail -f data/autoagent.log

# Restart
kill $(cat data/autoagent.pid)
bash deploy.sh
```

### No leads being collected
- Verify `LEAD_SOURCES` URLs are accessible from your server
- Try `curl "YOUR_LEAD_URL"` on the server to check connectivity
- Some sites block scraping; try adding more diverse sources

### Emails not sending
1. Enable 2-Step Verification on Gmail
2. Generate an App Password (not your normal password)
3. Enable "Less secure app access" is **not** needed with App Passwords
4. Check spam folder for test emails

### IMAP / Reply check not working
1. In Gmail → Settings → See all settings → Forwarding and POP/IMAP → Enable IMAP
2. Save changes and restart AutoAgent

### Running on Termux (Android)
```bash
pkg update && pkg install python git
pip install -r requirements.txt
bash deploy.sh
```
Access dashboard at `http://localhost:8000` while Termux is open.

### Upgrading
```bash
git pull origin main
pip install -r requirements.txt
# Restart service
bash deploy.sh
```

---

## 📁 Project Structure

```
Automated-work/
├── app/
│   ├── main.py              # FastAPI app + dashboard routes
│   ├── config.py            # Centralised configuration
│   ├── orchestrator.py      # Scheduler, retry logic, self-healing
│   └── agents/
│       ├── lead_collector.py # Web scraping + CSV storage
│       ├── site_generator.py # HTML site generation per lead
│       ├── email_agent.py    # SMTP outreach + IMAP reply check
│       └── tracker.py        # Event logging + monthly summaries
├── app/templates/
│   ├── dashboard.html        # Mobile-friendly dashboard UI
│   ├── client_site/          # Per-lead generated site template
│   └── email/                # HTML email templates
├── data/                     # Runtime data (CSV files, generated sites)
├── tests/
│   └── test_agents.py        # Pytest test suite (17 tests)
├── .env.example              # Configuration template
├── docker-compose.yml        # Docker Compose deployment
├── Dockerfile                # Container image
├── deploy.sh                 # One-tap deploy script
└── requirements.txt          # Python dependencies
```

---

## 📝 Notes

- **Cost:** Zero. All components use free tiers (Gmail SMTP free, no paid APIs required).
- **Privacy:** All data stays on your server. No third-party services receive your lead data.
- **Scale:** To increase lead volume, add more URLs to `LEAD_SOURCES`. To increase email volume, consider SendGrid free tier (100 emails/day) as an alternative to Gmail SMTP.
- **Legal:** Always include an unsubscribe option in outreach emails (already included in templates). Comply with CAN-SPAM / GDPR as applicable in your region.

---

*Built with Python · FastAPI · APScheduler · BeautifulSoup · Jinja2 · Docker*
