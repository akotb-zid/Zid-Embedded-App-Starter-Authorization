# Zid Embedded App Starter (Authorization)

A minimal Flask starter for the Zid Embedded Apps OAuth authorization flow. Implements steps 1–6 of the [Embedded Apps Authentication Flow](#) — install, token exchange, UUID registration, and iframe rendering — so you can focus on building your app logic.

> **Community project** — open source, open for improvements.
> This is not an official Zid package. Contributions and forks are welcome.

---

## What This Covers

| Step | Action |
|------|--------|
| 1 | Redirect merchant to Zid OAuth (`/install`) |
| 2 | Exchange `code` for `access_token` + `authorization` (`/callback`) |
| 3 | Generate UUID, register it with Zid, and store in SQLite |
| 4 | Serve a fixed Application URL (`/embedded/application`) |
| 5 | Receive `?token=<uuid>&language=en` from Zid iframe |
| 6 | Look up merchant by UUID and render the embedded page |

Includes the required CSP headers for Zid iframe embedding.

---

## What This Does NOT Handle

| Missing Feature | Reason / Note |
|----------------|---------------|
| **Refresh token rotation** | The app stores initial tokens but does not refresh them. You must implement `/refresh` and scheduled renewal for long-lived access. |
| **Token deletion on uninstall** | No webhook or endpoint deletes the lookup token at Zid or cleans the DB on merchant uninstall. Add a `DELETE` call when you receive Zid's uninstall notification. |
| **Production-hardened storage** | Uses local SQLite for demo purposes. Replace with a secure, scalable datastore in production. |
| **Multi-install / reinstall edge cases** | Old installs are deleted per `store_id`, but stale Zid-registered tokens are not cleaned up on Zid's side. |
| **HTTPS / production config** | Runs in debug mode on port 5000. Add gunicorn, env-based secrets, and HTTPS for production. |

---

## Quick Start

```bash
# 1. Clone and enter the project
git clone <your-repo-url>
cd zid_base_embeded_app

# 2. Create a virtual environment
python3 -m venv venv
source venv/bin/activate

# 3. Install dependencies
pip install flask requests

# 4. Edit configuration
#    Open app.py and update:
#    - CLIENT_ID
#    - CLIENT_SECRET
#    - REDIRECT_URI

# 5. Run
python app.py
```

---

## Routes

| Route | Purpose |
|-------|---------|
| `GET /install` | Redirects merchant to Zid OAuth for installation |
| `GET /callback` | OAuth callback — exchanges code, registers UUID, stores merchant |
| `GET /embedded/application` | Application URL — validates UUID, renders iframe content |

---

## Requirements

- Python 3.10+
- `flask`
- `requests`

---

## Related Documentation

- [Embedded Apps Authentication Flow](#) — Full 6-step auth flow guide
- [Zid API Docs](https://docs.zid.sa)

---

## License

MIT
