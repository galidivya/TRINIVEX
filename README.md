# TRINIVEX BY STARKTECH — VS Code Upgrade (Stage 3 MVP)

**GVP Infinity Hackathon | PS-EDU-04** — Personalised Learning Through Intelligent Diagnostic Question Selection.

This is the complete upgraded application, not an incremental patch. The project combines an existing React/TypeScript frontend, Flask/Python backend, and SQLite database created at first startup.

## Quick start (Windows / PowerShell)

Extract this ZIP to a new folder, open that folder in VS Code, and open a terminal. The root contains `backend`, `frontend`, and `tests`.

**Backend:**
```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe backend\app.py
```

Open **http://localhost:5000**. The prebuilt frontend is included and served by Flask, so a separate frontend installation is not required for the fastest demo.

**Optional frontend development mode** (a second terminal; requires Node.js and npm):
```powershell
cd frontend
npm ci
npm run dev
```
Open **http://localhost:5173**. To rebuild the bundled frontend, run `npm run build` in `frontend`.

Click **Demo Student** or **Demo Educator** on the login screen, or register a new student. Demo accounts are fictional and isolated from registered learners.

## Architecture

- **STARK** (`backend/engines/stark_engine.py`): difficulty-adjusted Bayesian Knowledge Tracing, mastery and uncertainty estimates, and a logistic-regression comparison model.
- **LOKI** (`backend/engines/loki_engine.py`): distractor-to-misconception rules, explanations and same-concept recovery. Review is required before remediation questions; resolution requires distinct correct evidence probing the targeted misconception.
- **STRANGE** (`backend/engines/strange_engine.py`): eligibility first (topic, subject, difficulty and remediation locks); expected information gain, weakness, difficulty match, misconception priority and repetition penalty rank eligible candidates.

The application stores independent mastery, difficulty, remediation progress and pending questions for each learner and concept. New registrations display Not Assessed until the first actual response. Server-generated answer-choice permutations keep diagnostic mappings correct while reducing position bias. Educator access is restricted to an assigned roster.

## Data provenance

- `backend/seed_data.py`: 5 subjects, 20 concepts, 40 predefined misconception rules, 120 original educational MCQs and synthetic demonstration histories.
- `backend/transfer_bank.py`: 22 additional curated questions, making 142 total.
- `backend/database.py`: schema, connection and backward-compatible migrations.
- `backend/item_calibration.py`: conservative item-level calibration when sufficient observations exist; otherwise concept-level priors.
- `backend/diagnostic_evaluation.py`: grouped student-held-out benchmark and a fixed-budget replay against random selection.

The research reference is [Results and Insights from Diagnostic Questions: The NeurIPS 2020 Education Challenge](https://arxiv.org/abs/2104.04034). No external Kaggle or Eedi dataset is imported in this MVP. Synthetic records are **not** real-student validation. Scores and benchmark metrics are computed, not hardcoded.

## Local SQLite database

No database file is included in this GitHub-ready bundle. First startup automatically creates `backend/trinivex.db` and seeds fictional demonstration users and the questions. Subsequent startups keep existing data.

This new clean copy does not contain your original registered student records. Keep your existing working project and its database backed up privately. If you wish to preserve an existing database, use the original in-place upgrade procedure rather than replacing your project with this clean distribution.

## Testing

From the project root after dependency installation:
```powershell
.\.venv\Scripts\python.exe tests\test_adaptive.py
```
The test runner copies an existing database to a temporary folder when available; otherwise it initializes a new disposable database. It never modifies the real project database.

See `TEST_REPORT.md` and `tests/results/` for verification and benchmark logs.

## Upload to GitHub (browser only)

1. Extract this ZIP to a new folder. Don't upload the ZIP itself as your only repository content.
2. At https://github.com/new create an empty repository, e.g. **TRINIVEX-VSCODE-UPGRADE**. Keep it private initially.
3. Select **uploading an existing file** or **Add file → Upload files**. Drag the extracted **contents** (including backend, frontend, tests, README and Git ignore file) into the repository.
4. Review the upload before clicking **Commit changes**. Do not upload any newly created database, virtual environment, node_modules or secrets. A .gitignore file does not filter browser uploads automatically, so always use the clean extracted copy.
5. Share repository access with authorized judges. GitHub holds the source code; it does not run the Flask backend.

## MVP limitations

This project demonstrates the adaptive workflow, not independently validated learning gains. The prototype uses a small curated question bank, synthetic histories, prior-based item parameters when data is sparse, and SQLite. Local use is appropriate for the hackathon; production deployment requires authentication/session hardening, content review, real-student validation and load testing.
