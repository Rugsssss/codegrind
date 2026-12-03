# CodeGrind

CodeGrind is a gamified platform for technical interview practice. It recommends coding questions for a target company and grades solutions automatically. XP, streaks, friends and study groups encourage users to practise each day.

## Contents

- [Technical highlights](#technical-highlights)
- [Features](#features)
- [Technology stack](#technology-stack)
- [Project structure](#project-structure)
- [Local setup](#local-setup)
- [Testing](#testing)
- [External APIs](#external-apis)
- [Real-time online status (WebSockets)](#real-time-online-status-websockets)
- [Authentication security](#authentication-security)
- [Error handling](#error-handling)
- [Known issues](#known-issues)
- [Credits](#credits)

## Technical highlights

- **Sandboxed code execution:** The backend sends each solution to Judge0 and grades it against hidden test cases. The browser never receives hidden inputs or expected outputs.
- **Real-time presence:** Django Channels pushes online and offline status over WebSockets. Only friends and study-group members receive the updates.
- **Multi-factor authentication:** TOTP two-step login with django-otp. Login and MFA lockout after 5 failures in 15 minutes.
- **Company readiness model:** A readiness percentage for each target company. It weights topic completion by the topic profile of that company.
- **Fault-tolerant integrations:** A Judge0 outage returns a clear 503 and does not affect the rest of the application. GitHub results are cached in the database for 24 hours. When GitHub is not available, the cached results are shown.
- **Gamification engine:** XP with attempt multipliers, levels, daily streaks with streak freezes, 21 badges, a daily challenge and shared group goals.
- **CI pipeline:** GitHub Actions runs Django checks, a missing-migration check, the full test suite against PostgreSQL and the frontend build.

## Features

- **Accounts:** Registration, login and logout. Onboarding sets the target company, experience level and language. Optional TOTP two-step login.
- **Questions:** A catalogue of 25 questions with topics and difficulty levels. Search, filters and company-based recommendations.
- **Coding:** A Monaco editor. Judge0 grades Python solutions against test cases.
- **Gamification:** XP for each question, with an attempt multiplier. Levels with titles from Intern to Principal. Daily streaks. A streak freeze is earned each 7 days and covers one missed day.
- **Daily challenge:** One question each day for all users. The first solve gives double XP.
- **Achievements:** 21 badges for coding milestones, streaks, levels, social activity and account security. A topic mastery radar, a 16-week activity heatmap and personal-best runtimes.
- **Company readiness:** The percentage of readiness for the target company, and the topics to study next.
- **Progress:** Results and XP breakdown for each submission. Progress by topic and difficulty. Recent activity.
- **Social:** Friend requests. Global, friends and group leaderboards. Friend activity. Study groups of up to 4 members.
- **Shared goals:** Group members set a group target, for example "solve 5 medium questions by Friday". Each solve by a member counts. Members get +10% XP while a goal is active. The group gets a notification when it completes the goal.
- **Notifications:** Notifications for friends, groups, level-ups, streaks and solved questions. Each notification links to the related page.

## Technology stack

| Layer | Technology | Version |
|---|---|---|
| Backend | Python | 3.12 |
| Database | PostgreSQL (Docker image `postgres:16-alpine`) | 16 |
| Frontend | Node.js / npm | 22 / 10 |
| External APIs | Judge0 CE (code execution, through RapidAPI), GitHub REST API (learning resources) | n/a |
| CI | GitHub Actions | n/a |

### Backend libraries (`backend/requirements.txt`, pinned)

| Library | Version | Use |
|---|---|---|
| Django | 5.2.17 | Web framework, ORM, authentication, sessions |
| djangorestframework | 3.16.1 | JSON API views, serializers, permissions |
| django-cors-headers | 4.9.0 | CORS for the Vite development server |
| django-otp | 1.7.5 | TOTP two-step login (MFA) |
| qrcode | 8.2 | MFA setup QR code (SVG) |
| psycopg / psycopg-binary | 3.3.5 | PostgreSQL driver |
| python-dotenv | 1.2.3 | Loads `.env` |
| channels, daphne | 4.3.2, 4.2.3 | WebSockets for live online status. Daphne serves `runserver` over ASGI. |
| requests | 2.32.3 | Judge0 and GitHub API calls |
| asgiref, sqlparse, typing_extensions | 3.12.1, 0.6.0, 4.16.0 | Django dependencies |

### Frontend libraries (`frontend/package.json`; exact versions in `package-lock.json`)

| Library | Version | Use |
|---|---|---|
| react, react-dom | ^19.2.8 | UI components |
| react-router-dom | ^7.18.4 | Client-side routing, protected routes |
| typescript | ~6.0.2 | Type checks |
| vite, @vitejs/plugin-react | ^8.3.0, ^6.1.1 | Development server (with `/api` proxy) and build |
| tailwindcss, @tailwindcss/vite, daisyui | ^4.3.3, ^4.3.3, ^5.7.42 | Styles (and custom CSS in `src/index.css`) |
| motion | ^13.4.1 | Animations and transitions |
| @monaco-editor/react | ^4.7.0 | Code editor |
| react-markdown | ^10.1.0 | Question descriptions |
| recharts | ^3.8.0 | Progress charts |
| lucide-react | ^1.47.0 | Icons |
| @base-ui/react, class-variance-authority, cn, tw-animate-css | ^1.8.0, ^0.7.1, ^0.4.0, ^1.4.0 | UI primitives and class helpers |
| @pxlkit/ui-kit, @pxlkit/core, @pxlkit/gamification, @pxlkit/ui | ^2.2.0, ^1.4.0, ^1.2.5, ^1.2.6 | Pixel-art UI components and icons (see [Credits](#credits)) |
| @fontsource-variable/geist, @fontsource/inter, @fontsource/press-start-2p | ^5.3.0 | Fonts (Press Start 2P is the pixel font) |
| oxlint, depcheck, @types/* | development only | Lint and types |

## Project structure

```text
backend/
  codegrind/    Django settings and root URLs
  users/        accounts, onboarding, authentication security, MFA
  questions/    question bank, Judge0 code runner, submissions
  progress/     XP, levels, streaks, progress summaries
  social/       friends, groups, leaderboards, notifications
  moderation/   moderator role and question publishing
frontend/
  src/pages/        one component for each route
  src/components/   shared UI (navbar, notifications, MFA settings, ...)
  src/api.ts        fetch wrapper (session cookie and CSRF token)
.github/workflows/  CI: Django checks and tests, frontend build
docker-compose.yml  local PostgreSQL
```

## Local setup

### Prerequisites

- Python 3.12
- Node.js 22
- Docker Desktop, for PostgreSQL
- A free Judge0 CE key from <https://rapidapi.com/judge0-official/api/judge0-ce>. You need the key only to run or submit code.

### 1. Set the environment variables

In the repository root, copy the example file:

```bash
cp .env.example .env
```

Then enter the values. Do not commit `.env`.

| Variable | Purpose | How to get it |
|---|---|---|
| `DJANGO_SECRET_KEY` | Signs sessions and CSRF tokens | Generate one: `python -c "import secrets; print(secrets.token_urlsafe(50))"` |
| `DJANGO_DEBUG` | Debug mode (`True` for local development) | Keep `True` for local use |
| `DJANGO_ALLOWED_HOSTS` | Host names that Django serves | Keep `localhost,127.0.0.1` |
| `POSTGRES_*` | Database connection | The default values agree with `docker-compose.yml` |
| `JUDGE0_API_KEY` | Runs and grades submitted code | Register free at <https://rapidapi.com/judge0-official/api/judge0-ce>. Subscribe to the free **Basic** plan. Copy the **X-RapidAPI-Key** from the endpoint page. |
| `JUDGE0_API_URL`, `JUDGE0_API_HOST` | Judge0 endpoint | Keep the default values |
| `GITHUB_TOKEN` | *Optional.* Higher GitHub rate limit for learning resources | GitHub → Settings → Developer settings → Personal access tokens. Create a fine-grained token with **no** permissions. |

To use MFA, you also need an authenticator app, for example Google Authenticator, Microsoft Authenticator or Authy. Refer to [Demo: MFA](#demo-mfa).

### 2. Start the database

```bash
docker compose up -d db      # PostgreSQL 16 on localhost:5432
docker compose ps            # make sure that it runs
```

### 3. Start the backend

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python manage.py migrate
python manage.py import_questions           # question bank and test cases (needs internet)
python manage.py build_company_profiles     # company recommendation data
python manage.py seed_demo                  # optional: demo users, see below

python manage.py runserver                  # http://127.0.0.1:8000
```

After you activate the virtual environment, run `python --version`. Make sure that it shows 3.12. If a shell alias points to a different version, run `unalias python`.

### 4. Start the frontend

Use a second terminal:

```bash
cd frontend
npm install
npm run dev                  # http://localhost:5173
```

Vite sends `/api` requests to the Django server. Open the application at <http://localhost:5173>.

### Demo data

`python manage.py seed_demo` creates four demo accounts. The password for each account is `Demo!Grind2026`.

| User | Setup |
|---|---|
| `demo_alex` | Main demo account: 2 friends, a pending friend request, and a study group with a shared goal ("Prep week sprint": 5 questions in 7 days) |
| `demo_sam` | Friend of alex, member of the group |
| `demo_jordan` | Friend of alex, pending group invitation |
| `demo_priya` | Sent a friend request to alex |

To reset the accounts to this state, run `python manage.py seed_demo --reset`.

## Testing

```bash
cd backend
python manage.py test        # full Django test suite (the database must be running)

# coverage report (pip install coverage)
coverage run --source=users,questions,progress,social \
  --omit="*/migrations/*,*/tests.py" manage.py test
coverage report

cd frontend
npm run build                # type check and production build
```

The backend suite contains more than 240 tests. CI (`.github/workflows/ci.yml`) runs on each push and pull request to `main`. It runs `manage.py check`, a missing-migration check, the full test suite against PostgreSQL and the frontend build.

## External APIs

### GitHub (learning resources)

The coding page has a **Learn more** panel. The panel shows the GitHub repositories with the most stars for the topic of the question. The backend calls the GitHub REST search API (`backend/questions/resources.py`, `GET /api/questions/<id>/resources/`).

- **Relevant results:** Each CodeGrind topic maps to a GitHub topic tag (`TOPIC_TAGS`). The search also uses `topic:algorithms`. The results are learning repositories, not keyword matches.
- **Database cache:** The `TopicResourceCache` table keeps the results for 24 hours. The backend calls GitHub a maximum of once each day for each topic. For the full catalogue, this is 15 searches each day. The unauthenticated limit of GitHub is 10 searches each minute. The cache stays after a server restart.
- **Fallback:** Network errors, timeouts (5 s), rate limits, server errors and incorrect responses all return HTTP 200. If cached results exist, the endpoint returns them with `"stale": true`. The panel then shows that GitHub is not available. If no cached results exist, the endpoint returns `"available": false`. The rest of the application is not affected. After a failure, the backend waits 5 minutes before it calls GitHub again.
- **Safe output:** The backend sends only `https://github.com/...` links to the browser. It shortens long descriptions.

To show the fallback:

1. Open a question one time. The backend saves the results.
2. Disconnect from the internet. Alternatively, set `GITHUB_SEARCH_URL` in `resources.py` to an incorrect host.
3. Make the saved results expire:

   ```bash
   python manage.py shell -c "from questions.models import TopicResourceCache as T; from datetime import timedelta; from django.utils import timezone; T.objects.update(fetched_at=timezone.now() - timedelta(days=2))"
   ```

4. Open the question again. The panel shows the saved repositories and a "GitHub is unreachable" note. Coding continues to operate.

### Judge0 (code execution)

Judge0 runs the submitted code (`backend/questions/judge0.py`). If Judge0 is not available, is slow or returns an error, Run and Submit return a 503 with a clear message. The backend saves the submission with status `ERROR`. It gives no XP and does not count an attempt. The rest of the application continues to operate.

Each question has one public sample test case in the editor. All other test cases are hidden. The browser receives only the pass or fail result for each hidden test case.

## Real-time online status (WebSockets)

Django Channels pushes the online status of friends over a WebSocket. The status changes immediately when a friend opens or closes CodeGrind.

- **Endpoint:** `ws://localhost:5173/ws/presence/`. Vite sends `/ws` to Django. The normal session cookie authenticates the socket. The server rejects logged-out users (close code 4401) and other origins.
- **Server:** `users/consumers.py` (`PresenceConsumer`) and `users/presence.py`. A user is online while one or more tabs have an open socket. The server sends a change only to friends and study-group members. "Appear offline" hides the user immediately.
- **Messages:** On connection, the client receives `{"type": "snapshot", "users": [...]}`. Each change then sends `{"type": "presence", "id", "username", "online", "last_seen"}`. The client sends `{"type": "refresh"}` to get a new snapshot, for example after it accepts a friend.
- **Client:** `frontend/src/components/Presence.tsx` keeps one shared socket for all logged-in pages. It reconnects with backoff, shows a **LIVE** badge while connected and shows a toast when a friend comes online.
- **Operation:** No extra step is necessary. Daphne (in `INSTALLED_APPS`) lets `python manage.py runserver` serve HTTP and WebSockets. The channel layer is in memory for one development server. For more than one server process, use `channels-redis`.

**Demo:** Log in as `demo_alex` in one browser. Log in as `demo_sam` in a different browser or a private window. Open the profile page. Close and open the tab of Sam. Look at the friends list of Alex.

## Authentication security

Login uses Django sessions with an HttpOnly cookie and CSRF protection. These measures are also applied:

| Measure | Type | Location |
|---|---|---|
| Password complexity: 8 or more characters with upper case, lower case, a number and a special character. Common, numeric-only and username-like passwords are rejected. | Simple | `users/validators.py`, `AUTH_PASSWORD_VALIDATORS` |
| A session expires after 30 minutes of inactivity. Each request extends it. | Simple | `SESSION_COOKIE_AGE`, `SESSION_SAVE_EVERY_REQUEST` |
| Lockout after 5 failed logins or MFA codes in 15 minutes. Unknown usernames get the same response. | Simple | `users/lockout.py` |
| TOTP two-step login with an authenticator app (django-otp) | Advanced | `users/views.py` (`Mfa*View`) |

The API accepts only session authentication. HTTP Basic is disabled. Thus, a client cannot send a password directly to an endpoint to bypass MFA.

### Setup

In `backend/`, with the virtual environment active:

```bash
pip install -r requirements.txt   # adds django-otp and qrcode
python manage.py migrate          # creates the otp_totp tables
```

No new environment variables are necessary.

### Demo: MFA

1. Log in and open **Profile → Account security**.
2. Click **Set up two-step login**. Scan the QR code with an authenticator app, or type the key.
3. Enter the 6-digit code and click **Turn on**. MFA is enabled only after a valid code.
4. Log out and log in again. After the password, the application asks for a code. Until you enter it, each API returns 403.
5. The application rejects incorrect codes. After 5 incorrect codes, it locks the account for 15 minutes. You cannot use a code two times.
6. To turn off MFA, enter your password and a current code in **Account security**.

### Recovery (lost authenticator)

First, confirm the identity of the user. Then an administrator runs:

```bash
python manage.py reset_mfa <username>
```

This command removes the MFA device of the user. The user can then log in with the password and set up MFA again.

### Authentication API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/auth/csrf/` | Sets the CSRF cookie before the first login or registration POST |
| POST | `/api/auth/login/` | Returns the user, or `{"mfa_required": true}` for MFA accounts |
| POST | `/api/auth/mfa/verify-login/` | `{code}`: completes an MFA login (in 5 minutes or less after the password step) |
| GET | `/api/auth/mfa/status/` | `{enabled}` |
| POST | `/api/auth/mfa/setup/` | Starts enrolment. Returns the QR code (SVG) and the manual key. |
| POST | `/api/auth/mfa/enable/` | `{code}`: confirms enrolment |
| POST | `/api/auth/mfa/disable/` | `{password, code}`: turns off MFA |

## Error handling

- Validation, permission and not-found errors return the usual DRF JSON (`{"detail": ...}` or messages for each field). The frontend shows the message next to the related form or action.
- The backend logs each unexpected server error with its traceback to the `runserver` console. The client receives only a generic 500 response: `{"detail": "Something went wrong on our side..."}` (`codegrind/exceptions.py`). The browser never receives stack traces or settings.
- External service failures do not stop the application. A Judge0 outage returns a 503 with a clear message. A GitHub outage shows the cached results.

## Known issues

- The application grades only **Python**. The question data (Exercism canonical data) has no typed function signatures. Grading for Java, C++ or JavaScript needs more metadata for each question. The editor shows these languages as "coming soon".
- The free Judge0 tier has a rate limit. Many quick submissions can cause the "code runner unavailable" message. Wait a short time and try again.
- The login lockout counters use the in-memory cache of Django. The counters reset when the backend restarts. Different backend processes do not share them.
- Only desktop browsers (Chrome and Firefox) are supported. Mobile layouts are not supported.

## Credits

- Pixel-art components and icons: [PXLKIT](https://pxlkit.xyz) ([GitHub](https://github.com/joangeldelarosa/pxlkit)). The UI kit code has the MIT licence. The icon art is source-available and free for community use **with visible attribution**. The application footer shows this attribution.
- Questions and test cases: [Exercism problem specifications](https://github.com/exercism/problem-specifications) (MIT).
- Press Start 2P font: CodeMan38 (SIL Open Font License).
