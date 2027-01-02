# Collectabase 🎮

A self-hosted, sleek, and fully automated **collection manager** for games, consoles, Funko Pops, anime figures, comics, and more. Your free, robust alternative to CLZ Games — with smarter pricing, beautiful UI, and complete control over your data.

This fork builds on the original [`TheDachlatte007/collectabase`](https://github.com/TheDachlatte007/collectabase) and adds:

- **Optional single-user login** (`COLLECTABASE_REQUIRE_LOGIN=true`) with an in-app first-run setup, salted scrypt hashes, HttpOnly sessions and CLI password recovery. The legacy `ADMIN_API_KEY` is removed.
- **Windows desktop package** for the Stable channel (portable or installer) that runs without Docker; see [docs/windows-desktop.md](docs/windows-desktop.md).
- **Security hardening** for static file serving, CSV imports, and PriceCharting URL validation (allowlisted hosts and origin-relative product paths).
- **Refreshed dependencies and runtimes** — Python 3.11 → 3.14, Node 20 → 26, plus current FastAPI, Starlette, SQLAlchemy, Alembic, HTTPX, Uvicorn, Vite, Vue Router, Pinia, and TypeScript releases.
- **Expanded eBay price tracking** with marketplace-aware Browse searches, shipping opt-in, per-condition estimates, and multi-source price history.
- **CSV import tooling** with a documented column format, duplicate detection by physical copy, and a downloadable sample file, including Japanese and other non-Latin titles.
- **Unraid Stable and Beta templates** plus a GitHub Actions workflow that publishes the container image to GHCR.

### Stable and Beta channels

- **Stable:** [`v1.2.0`](https://github.com/Collerico/collectabase/releases/tag/v1.2.0) — the recommended release.
- **Beta:** the `beta` branch carries the next pre-release for testing; it may contain bugs. Each Beta tag pins one specific build, while the branch moves forward.

Beta keeps the existing Docker Compose paths and environment-variable names. Before switching, create a full backup including the database and uploaded files. From an existing checkout of this fork (`origin` points to `Collerico/collectabase`), switch in place with `git fetch origin beta`, then `git switch --track -c beta origin/beta` on first use (or `git switch beta` afterward), and run `docker compose up -d --build`. Startup automatically applies pending Alembic migrations before serving requests. If the checkout is from upstream, add this fork as a remote and fetch `beta` from it first. Beta can advance the SQLite schema; do not start Stable against a Beta-migrated database. For rollback, stop Beta, restore the pre-Beta database and uploads at the same host paths **before starting Stable**, then start Stable. Do not use Beta’s Restore screen for rollback; it migrates restored backups forward to the Beta schema. Data created after that backup must be exported separately. Do not run Stable and Beta against the same database concurrently. The rolling Beta image is `ghcr.io/collerico/collectabase:beta`; each tagged Beta also has an immutable version tag.

<!-- Save your screenshots as: docs/screenshot-collection.png, docs/screenshot-detail.png, docs/screenshot-stats.png, docs/screenshot-prices.png -->

| Collection Overview | Item Detail |
|:---:|:---:|
| ![Collection](docs/screenshot-collection.png) | ![Detail](docs/screenshot-detail.png) |

| Statistics | Price Browser |
|:---:|:---:|
| ![Stats](docs/screenshot-stats.png) | ![Prices](docs/screenshot-prices.png) |

---

## ✨ Features

### 📊 Collection Management
- Track **games, consoles, controllers, accessories, Funko Pops, anime figures, comics, and vinyl** — all in one place
- Multi-image support with primary cover selection
- Quantity tracking, condition grading, completeness status
- Barcode scanning (UPC/EAN) for quick item lookup
- Wishlist with max price alerts
- Personal play status (backlog, playing, completed, abandoned), optional 1–10 rating and play notes, with a play-status filter and rating sorting in the collection; optional IGDB community rating on collection cards, scaled to 10 and switchable in Settings; More menu includes a batch tool to fill missing IGDB ratings
- Printable collection report (PDF via browser print) and privacy-safe CSV under **More → Collection Report**

### 💰 Smart Price Tracking
- **Automated market pricing** via PriceCharting catalog scraping
- **eBay Browse API** as intelligent fallback with item-type-aware filtering
- **IQR-based outlier detection** for accurate median prices
- Background bulk price updates on your schedule
- Full price history per item with interactive charts
- Manual price override — you stay in control

### 🔍 Auto-Enrichment
- Cover art and metadata via **IGDB**, **RAWG**, and **GameTDB**
- Funko Pop images via **eBay proxy** (no HobbyDB API needed)
- Anime figure images via **eBay proxy** (no MFC API needed)
- Comic metadata via **ComicVine**
- Local image caching — no broken hotlinks

### 📈 Analytics & Insights
- Collection value over time (daily snapshots)
- Profit/loss per item and platform
- Top valuable items & biggest gainers
- Platform, condition, and item type breakdowns

### 🖥️ Premium UI
- Responsive glassmorphism dark mode design
- Collapsible desktop sidebar + mobile bottom navigation
- Installable as **Progressive Web App** (PWA)
- Full keyboard/barcode scanner support

---

## 🏗️ Tech Stack

| Layer | Technology |
|-------|-----------|
| **Backend** | FastAPI · Python 3.14 · SQLAlchemy · Alembic · SQLite |
| **Frontend** | Vue 3 (Composition API) · Vite · Pinia · Chart.js |
| **Deployment** | Docker · Portainer-ready · Health Check built-in |

---

## 🚀 Quick Start

### Docker Compose (recommended)

```bash
git clone https://github.com/Collerico/collectabase.git
cd collectabase
docker-compose up -d --build
```

Open **http://localhost:8000** — done.

> **Camera barcode scanning:** browsers allow camera access only on `https://` sites or `http://localhost`. For mobile scanning through a LAN address or public Portainer deployment, place Collectabase behind HTTPS first.

### Portainer Stack

Create a new Stack and paste the contents of `docker-compose.yml`, or point to this repository.

### Unraid (Community Applications)

Choose **Collectabase** for Stable (`ghcr.io/collerico/collectabase:latest`) or **Collectabase Beta** for the rolling Beta channel (`ghcr.io/collerico/collectabase:beta`). The `beta` image tag moves to each new prerelease; `latest` continues to follow Stable. Unraid's update check can then detect the changed image digest for the selected channel.

To pin an exact release instead of following a channel, edit the container in **Advanced View** and set **Repository** to the full image tag, such as `ghcr.io/collerico/collectabase:1.2.0` or `ghcr.io/collerico/collectabase:1.1.1`. Versioned tags stay pinned while `beta` moves forward.

Both templates use the same paths and environment settings. Run only one channel against a database at a time. Before switching to Beta, back up the database and uploads; Beta may migrate the database forward. To return to Stable, restore that pre-Beta backup before starting the Stable image. The tag itself does not send a notification; Unraid must check the registry for updates.

### Windows desktop

The Stable channel also ships a Windows 11 package that runs without Docker: an installer with standard (Program Files) or portable (chosen folder) modes plus a portable ZIP. The app binds only to `127.0.0.1`, starts on port 1337, and stops from the **Quit** button or the tray icon. Setup, SmartScreen notes and build-from-source steps are in [docs/windows-desktop.md](docs/windows-desktop.md). The optional login gate applies to the 1.2.0 Windows build; the 1.1.1 package published earlier does not include it.

### Persistent Data

| Volume | Purpose |
|--------|---------|
| `COLLECTABASE_DATA_DIR:/app/data` | SQLite database |
| `COLLECTABASE_UPLOADS_DIR:/app/uploads` | Locally cached cover images |
| `COLLECTABASE_BACKUP_DIR:/app/backups` | Automatic portable ZIP archives |

For local Docker these default to `./data`, `./uploads`, and `./backups`. For Portainer or TrueNAS, copy `stack.env.example` to `stack.env` and set absolute paths on a local ZFS dataset. Do not place SQLite on an SMB share or Windows mapped drive: bind a local host path into the container and share it separately for read-only access if needed.

Your data survives container restarts, rebuilds, and image updates as long as these host paths remain unchanged.

### Full Backup & Restore

The Settings page can create a single portable Collectabase ZIP backup. It includes collection data, lots, sales, price history, the local Price Browser catalog, and uploaded images.

Provider credentials can be included only as a separately encrypted payload protected by a backup password. The login password is never included in backups.

To restore a collection, upload the ZIP in Settings, inspect its contents, then type `RESTORE` to confirm. Collectabase validates the archive and creates a safety backup under `data/backups/` before replacing the active collection.

### Automatic Local Backups

Automatic backups run daily at 02:15 by default and are stored under the configured `COLLECTABASE_BACKUP_DIR` (`./backups` locally). They include collection data, the local Price Browser catalog, and uploaded images, but never provider credentials. Older installations without a backup directory configured continue to use `data/backups/`. Configure retention or disable the schedule in **Settings > Maintenance Jobs**. Manual full backups remain the option for a portable backup with optional encrypted provider credentials.

## 📥 CSV Import

Open the **Import** page and upload a UTF-8 CSV file (a leading BOM is accepted, so Excel exports work directly). UTF-8 covers Japanese, Chinese, Korean, Cyrillic, and accented Latin titles; separators must be commas and fields containing commas, quotes, or line breaks must be wrapped in double quotes.

| Column | Required | Notes |
|--------|----------|-------|
| `Title` | yes | Original title, any language |
| `Platform` | yes | Existing platform name; unknown names are created automatically |
| `Type` | no | `game`, `console`, `controller`, `accessory`, `figure`, ... (defaults to `game` or is inferred) |
| `Region` | no | e.g. `PAL`, `NTSC`, `JP`, `US`; part of the duplicate identity |
| `Condition` | no | e.g. `Mint`, `Good`, `Fair`; part of the duplicate identity |
| `Completeness` | no | e.g. `Loose`, `CIB (Complete In Box)`; part of the duplicate identity |
| `Barcode`, `Purchase Price`, `Value`, `Location`, `Notes` | no | Prices accept `12.50` or `12,50` |
| `Wishlist` | no | `yes`, `true` or `1` marks the row as a wishlist entry |
| `Play Status`, `Personal Rating`, `Play Notes` | no | `Play Status` accepts `none`, `backlog`, `playing`, `completed`, `abandoned`; rating is 1–10 |
| `Community Rating` | no | IGDB community score 0–100 (optional) |

Headers are matched case-insensitively. Two rows are treated as the same physical copy only when title, platform, type, region, condition, and completeness all match; the importer reports those as `skipped_duplicates`. The **Download sample CSV** button (or `GET /api/import/csv/sample`) returns a ready-to-edit example with a Japanese title, a PAL row, and empty optional fields.

---

## 🔑 Configuration

All API keys are managed through the **Settings page** — no `.env` file editing required.

| Provider | Purpose | Get Key |
|----------|---------|---------|
| **IGDB** | Game cover art & metadata | [Twitch Dev Console](https://dev.twitch.tv/console/apps) |
| **RAWG** | Alternative metadata provider | [RAWG.io](https://rawg.io/apidocs) |
| **eBay** | Fallback market prices + Funko/Figure images | [eBay Developers](https://developer.ebay.com/) |
| **PriceCharting** | Primary market prices (optional token) | [PriceCharting](https://www.pricecharting.com/) |

> **Note:** PriceCharting scraping works without an API token. The token is only needed for the official API fallback.

### Login protection

By default Collectabase stays fully open: anyone who can reach the port gets the same access as before, with no network restriction. Set `COLLECTABASE_REQUIRE_LOGIN=true` to require a single-user login before any data or uploaded file is served. There is no multi-user support and no default account.

On the first start with login enabled, the app shows a setup page where you choose the username and password. For safety this first setup must be completed from a local or private network; later logins work from any network. Only a salted scrypt hash is stored in the database: no password is written to environment variables or logs. The existing collection is kept and the login is simply added in front of it. Disabling the variable and starting again removes the login requirement; re-enabling it brings the login page back with the same credentials.

Provider credentials remain managed from the Settings page.

#### Password recovery

If the password is lost, reset it from a shell inside the container (no email required):

```bash
docker exec -it collectabase python -m backend.cli reset-password
```

The command prompts for a new password, stores only its hash, and signs out every active session. This is also the recovery path when login was disabled and re-enabled after the password was forgotten. Keep the command available to the container administrator only.

---

## 🛠️ Local Development

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Optional backend test dependencies (includes the runtime lock)
pip install -r requirements-test.txt

# Create/update database schema
alembic upgrade head

# Start API server
uvicorn backend.main:app --reload
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

The Vite dev server proxies API requests to the backend on port 8000.

---

## 🐳 Docker Health Check

Collectabase includes a built-in health endpoint at `/api/health`:

```json
{
  "status": "healthy",
  "version": "1.2.0",
  "database": "ok",
  "uptime_seconds": 3600
}
```

The Docker image runs a health check every 30 seconds. Portainer and Docker Desktop will show the container health status automatically.

---

## 🗂️ Project Structure

```
collectabase/
├── backend/
│   ├── api/routes/       # FastAPI route modules
│   ├── services/         # Lookup, pricing, scraping logic
│   ├── db/               # SQLAlchemy models & session
│   ├── alembic/          # Database migrations
│   ├── main.py           # App entry point
│   ├── scheduler.py      # Background job scheduler
│   └── price_tracker.py  # Price fetching orchestration
├── frontend/
│   ├── src/views/        # Vue page components
│   ├── src/api/          # API client layer
│   └── public/           # PWA manifest, icons, service worker
├── docker-compose.yml
├── Dockerfile
└── README.md
```

---

## 📝 License

MIT License. Built with ❤️ for collectors.

---

## Support the project

If Collectabase is useful to you and you want to support development, you can support the original project's creator here:

☕ Ko-fi: https://ko-fi.com/thedachlatte007

Your support helps with development, testing, and maintenance.

---
## Legal / Disclaimer

This project is provided "as is", without warranty of any kind.

Collectabase may integrate with or display third-party data, images, or metadata. All respective trademarks, images, and content remain the property of their respective owners.

Users are responsible for ensuring their usage complies with applicable laws and the terms of any third-party services they connect to.

