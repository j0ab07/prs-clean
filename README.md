# Pandemic Resilience System (PRS)

A web app for managing scarce goods and vaccination records during a pandemic. The public, merchants and government officials each get their own level of access.

Built with Django, Django REST Framework and SQLite, with a plain HTML, CSS and JavaScript dashboard.

> This is a university project for learning, not a production health system. Do not put real personal data in it.

## What it does
- **PRS ID:** each person registers once, using their national identifier, and gets a unique PRS ID.
- **Purchase limits:** critical items (e.g. masks, milk) have a daily or weekly limit per person, and can be limited to one day of the week.
- **Stock:** each sale is taken out of the merchant's stock, and refused if there is not enough.
- **Vaccination records:** people upload their own records, which stay *Pending* until an official confirms them.
- **Audit log:** every change an official makes through the API is recorded and cannot be edited there.

## Setup
You need Python 3.10 or newer (tested on 3.11) and Git.

```bash
git clone https://github.com/j0ab07/prs-clean.git
cd prs-clean
python -m venv venv
source venv/bin/activate        # Windows PowerShell: venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and replace the placeholders with **your own** values. The app stops with a message until you do.

| Name | What to put |
|---|---|
| `SECRET_KEY` | Output of `python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"` |
| `ENCRYPTION_KEY` | Output of `python -c "import secrets; print(secrets.token_hex(16))"`. Keep a copy: without it, encrypted data cannot be read. |
| `DEBUG` | `True` for local development. Remove it on a real server, where the app then forces HTTPS. |
| `DEFAULT_ADMIN_PASSWORD` | Only needed by `python manage.py reset_users`, which **deletes all PRS data**. |

Then create the database and start the app:

```bash
python manage.py migrate
python manage.py runserver
```

- Dashboard: http://localhost:8000/
- API documentation: http://localhost:8000/api/docs/

### Creating the first government official
Nobody can sign up as an official. Register a normal account on the dashboard, then run:

```bash
python manage.py make_official their_username
```

After that, officials can appoint others by sending `{"username": "..."}` to `POST /api/v1/government-officials/`.

## Who can do what

| Records | Public | Merchant | Government |
|---|---|---|---|
| Individuals | Own: create, read, update | No access | All |
| Merchants | Read (no licence shown) | Own: create, read, update | All |
| Critical items | Read | Read | All |
| Merchant stock | Read | Own: create, read, update | All |
| Purchases | Own: create, read | Own shop: create, read, update quantity | All |
| Vaccination records | Own: upload, read | No access | All |
| Government officials | No access | No access | List, appoint, remove |
| Access logs | No access | No access | Read only |

All endpoints are under `/api/v1/` and need an `Authorization: Bearer <token>` header, except `register/`. Get a token from `POST /api/token/`.

## Security design

| Risk | What the app does | Where |
|---|---|---|
| Reading other people's data | Two checks: which actions a role may use, then which records that user can reach. Anything not listed is refused. | `prs/permissions.py`, `get_queryset` in `prs/views.py` |
| Making yourself an official | Registration only offers public and merchant accounts | `RegisterSerializer` |
| Stolen database | National identifiers and business licences are encrypted with AES-256 (EAX mode), which also detects tampering. The API only returns the last four characters. | `prs/fields.py` |
| Registering twice to double a limit | A keyed hash (HMAC-SHA256) of each identifier must be unique | `lookup_hash` in `prs/fields.py` |
| Two sales at once passing the same check | Limit, stock and sale are handled in one locked transaction | `prs/purchasing.py` |
| Password guessing | 10 login attempts a minute per address, and Django's password rules at sign-up | `prs/throttles.py` |
| Script injection | Table rows are built with `textContent`, never from HTML strings | `addRow` in `static/script.js` |
| Unsafe settings | Debug mode is off, and other websites are blocked (CORS), unless `.env` says otherwise | `prs_api/settings.py` |

## Tests

```bash
python manage.py test
```

The tests act as each kind of user and try to break the rules above, e.g. reading someone else's vaccination record or buying with a negative quantity.

## Known limits
- Nobody checks that a national identifier really belongs to the person who enters it.
- Dates of birth and vaccination details are protected by access control but not encrypted.
- Only changes are logged, not views, and changes made in Django's `/admin/` site go to its own history instead.
- The login limit does not cover `/admin/`. It is also counted per server process, so a larger deployment needs a shared cache such as Redis.
- Allowed purchase days use UTC.
- SQLite suits a demo. Use PostgreSQL for real traffic.

## Upgrading from the first version
The first version stored identifiers as one-way hashes, which cannot be converted. Rename or delete the old `db.sqlite3` and run `python manage.py migrate` again.

## AI assistance
The original app was a university project. The security review, fixes and tests in this version were done with help from an AI assistant (Claude).
