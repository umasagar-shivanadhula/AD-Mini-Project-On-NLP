# Next-Gen NLP Hub (Flask)

A full-stack NLP web app: a Flask backend with an HTML, CSS and JavaScript
frontend, user accounts and a personal analysis history.

## Features

| Feature | How it works |
|---|---|
| Sentiment analysis | TextBlob polarity and subjectivity, shown on a gauge |
| Summarization | Transformers, `sshleifer/distilbart-cnn-12-6`, with compression ratio |
| Keyword extraction | NLTK preprocessing, then term frequency, shown as tags |
| Text classification | Transformers zero-shot, `typeform/distilbert-base-uncased-mnli`, 8 topics, shown as confidence bars |

**Accounts and history**

- Register, log in and log out (Flask-Login)
- Passwords stored only as salted hashes (`werkzeug.security`)
- CSRF protection on forms and API calls (Flask-WTF), with server-side validation
- Feature pages and the analysis API require login; the home page is public
- "My History" saves the feature, a snippet of up to 200 characters, the result
  and the time. Each user sees and deletes only their own entries.

**Interface**

- Responsive layout, light and dark mode (the choice is remembered)
- Word and character counter, sample text, `.txt` upload, clear and copy result
- Loading spinner, error messages as toasts, keyboard focus styles and labels

## Run it in GitHub Codespaces (or Linux / macOS)

```bash
cd flask_app
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
cp .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"   # paste into SECRET_KEY in .env
python app.py
```

Open port 5000 (Codespaces offers an "Open in Browser" prompt; locally use
http://127.0.0.1:5000), then create an account. The first run needs internet:
NLTK data is downloaded at startup, and each Transformers model on its first use.

## Run it on Windows (PowerShell)

```powershell
cd flask_app
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python app.py
```

If PyTorch fails to load with a DLL error, use Codespaces.

## Configuration

Settings come from environment variables or `flask_app/.env` (ignored by Git).

| Variable | Default | Purpose |
|---|---|---|
| `SECRET_KEY` | random at each start | Signs sessions and CSRF tokens. Set it so restarts do not log users out. |
| `DATABASE_URL` | `sqlite:///nlp_hub.db` | Database. The default file is created in `flask_app/instance/`. |
| `SESSION_COOKIE_SECURE` | `false` | Set to `true` when the app is served only over HTTPS. |

## Test

```bash
python -m pytest tests
```

The tests use an in-memory database. The two Transformers features are tested
with stand-in models, so no model is downloaded. NLTK data is still needed.

## Project structure

```
app.py                  entry point: loads .env and creates the app
nlp_hub/
  __init__.py           app factory (create_app)
  config.py             settings from environment variables
  extensions.py         database, login manager, CSRF
  models.py             User and AnalysisRecord
  routes.py             NLP Blueprint: pages and POST /api/<name>
  errors.py             HTML and JSON error responses
  preprocessing.py      tokenize, remove stop words, lemmatize
  modules/              one class per NLP feature, discovered automatically
  auth/                 Blueprint: register, log in, log out
  history/              Blueprint and service: saved analyses
templates/              Jinja2 pages that extend base.html
static/css, static/js   design system and page scripts
tests/                  pytest: NLP, authentication, history
```

## Routes

| Route | Login | Purpose |
|---|---|---|
| `GET /` | no | Home page |
| `GET /api/modules` | no | List of features |
| `GET`, `POST /auth/register` | no | Create an account |
| `GET`, `POST /auth/login` | no | Log in |
| `POST /auth/logout` | yes | Log out |
| `GET /features/<name>` | yes | Feature page |
| `POST /api/<name>` | yes | Run an analysis (JSON `{"text": "..."}`, header `X-CSRFToken`) |
| `GET /history/` | yes | My History |
| `POST /history/<id>/delete` | yes | Delete one entry |

## Add a feature

Create one file in `nlp_hub/modules/`. The home card, navigation link, page,
protected API route and history saving appear automatically. Results are shown
as a simple list until you add a view for them in `static/js/feature.js`.

```python
from .base import NLPModule

class WordCountModule(NLPModule):
    name = "wordcount"
    title = "Word Count"
    description = "Counts the words."
    sample = "Count the words in this sentence."   # optional

    def run(self, text):
        return {"words": len(text.split())}
```

## Screenshots

| Home | Dark mode |
|---|---|
| ![Home page](docs/screenshots/home.png) | ![Home page in dark mode](docs/screenshots/home-dark.png) |

| Sentiment analysis | Keyword extraction |
|---|---|
| ![Sentiment result with gauge](docs/screenshots/sentiment.png) | ![Keyword tags](docs/screenshots/keywords.png) |

| My History | Mobile |
|---|---|
| ![History page](docs/screenshots/history.png) | <img src="docs/screenshots/mobile.png" alt="Home page on a phone" width="260"> |

## Limitations

- No limit on repeated login attempts, no password reset and no email check.
- The database tables are created at startup; there are no migrations.
- `python app.py` starts Flask's development server. Use a production WSGI
  server before putting the app on the public internet.
