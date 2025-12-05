# FindIt Fast — Campus Lost & Found (MVP)

A lightweight Flask + SQLite web app to post and search lost/found items, with a simple claim workflow and demo admin dashboard.

## Quick Start
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env  # edit secrets if desired
python app.py  # first run will init DB automatically
# Visit http://localhost:5000
```

### CLI DB init (optional)
```bash
flask --app app.py init-db
```

## Features
- Post Lost or Found items with optional images
- Browse/filter/search listings
- Claim workflow for Found items (verification prompt support)
- Minimal Admin dashboard (status changes: active/claimed/hidden/archived)
- Image uploads stored under `static/uploads` (demo only)

## Next Steps
- Replace demo admin gate with real auth/SSO
- Add email notifications and scheduled archival
- Harden image handling (virus scan, CDN)
- Unit/integration tests and CI
