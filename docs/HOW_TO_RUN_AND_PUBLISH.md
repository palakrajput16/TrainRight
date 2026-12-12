# How to run, check and publish TrainRight

Commands are for **Windows PowerShell 5.1**. macOS and Linux: same commands, use `python3` and forward slashes.
PowerShell does not accept `&&`. Run commands one line at a time.

---

## Part 1: Run it

### 1. Unzip
```powershell
Expand-Archive -Path "C:\Users\HP\Downloads\TrainRight.zip" -DestinationPath "C:\Users\HP\TrainRight_unzipped" -Force
cd C:\Users\HP\TrainRight_unzipped\TrainRight
dir
```
You should see `README.md`, `requirements.txt`, `app`, `src`, `tests`, and so on. If you only see another `TrainRight` folder, `cd TrainRight` once more.
Change the paths if your zip or folder is somewhere else.

### 2. Check Python (3.10 or newer)
```powershell
python --version
```
If it is not found, install Python from python.org and tick **Add python.exe to PATH** on the first screen, then open a new PowerShell window.
Use `python`, not `py`, if `py` points to a very new version that packages do not support yet.

### 3. Install packages
```powershell
python -m pip install -r requirements-dev.txt
```
`requirements.txt` is the slim set (pipeline, tests, dashboard). `requirements-dev.txt` adds what is needed to rebuild the Excel file, PDFs, deck and notebooks. Takes a few minutes. Warnings about scripts not being on PATH are harmless.

### 4. Run the pipeline
```powershell
python src\run_pipeline.py
```
Expected: row counts for the raw tables, a cleaning log table, row counts for the cleaned tables, and a path ending in `sample_weekly_report.xlsx`.
It takes 30 to 90 seconds. Rerunning gives identical results (fixed seed).

### 5. Run the tests
```powershell
python -m pytest tests
```
Expected: all tests pass (the last line says `passed`).

### 6. Open the dashboard
```powershell
python -m streamlit run app\streamlit_app.py
```
A browser tab opens at http://localhost:8501. If it does not, open that address yourself. Stop it with Ctrl+C in PowerShell.
If you use the plain `streamlit run app\streamlit_app.py` form and PowerShell says it is not recognised, keep using `python -m streamlit`.
If it asks for an email on first run, just press Enter.

### 7. Look at the deliverables
```powershell
start reports\executive_summary.pdf
start reports\findings.pdf
start excel\TrainRight_MIS.xlsx
start presentation\TrainRight_Case_Study.pptx
start reports\figures\dashboard.png
```
Click **Enable Editing** if Excel asks.

---

## Part 2: Check it (what good looks like)

| Check | Where | Expect |
|---|---|---|
| Pipeline ran | terminal | no red errors, ends with the weekly report path |
| Tests | `python -m pytest tests` | all pass |
| Data quality | `data\processed\data_quality_log.csv` | a list of issues with counts and actions |
| Nothing silently deleted | `data\processed\quarantine_*.csv` | removed rows with a reason column |
| Headline numbers | Streamlit Overview tab, Excel `11_Dashboard`, `reports\results.json` | 200 employees, about 88.4% accuracy, about 95.5% SLA, 96.6% completion, 51.5% proficient |
| Excel is live | `08_Daily_MIS`: change the yellow cohort or date cell | numbers change |
| Excel has no errors | any sheet | no `#REF!`, `#NAME?` or `#DIV/0!` |
| Filters work | Streamlit sidebar: pick only C3 | employees shows 50 and the other cards change |
| Reproducible | run `python src\run_pipeline.py` twice | same numbers |

Optional PostgreSQL check (needs PostgreSQL installed and its password):
```powershell
python scripts\validate_postgres.py
```
It builds a database, loads the data, runs all 12 queries and writes `reports\postgres_validation.md`.
It looks for `psql` on PATH and in `C:\Program Files\PostgreSQL\<version>\bin`.

Rebuild every deliverable (Excel, PDFs, deck, figures, notebooks, README) from scratch:
```powershell
python src\build_all.py
```

---

## Part 3: Publish to GitHub

### One-time setup
1. Install Git for Windows from https://git-scm.com/download/win (defaults are fine), then open a **new** PowerShell window.
2. Create a free account at https://github.com if you do not have one.
3. Tell Git who you are (use the email on your GitHub account):
```powershell
git config --global user.name "Your Name"
git config --global user.email "you@example.com"
```

### Create the empty repository on GitHub
1. Go to https://github.com/new
2. Repository name: `TrainRight`
3. Description: `Training effectiveness and quality analytics: Python pipeline, SQL, statistics, Excel MIS and a Streamlit dashboard (synthetic data)`
4. Choose Public (or Private if you want to review first).
5. **Do not** tick "Add a README", ".gitignore" or a licence. The project already has them.
6. Click **Create repository**. Keep the page open, you need its address.

### Commit and push
From the project folder:
```powershell
cd C:\Users\HP\TrainRight_unzipped\TrainRight
git init
git add .
git commit -m "TrainRight: training effectiveness and quality analytics"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/TrainRight.git
git push -u origin main
```
Replace `YOUR_USERNAME`. A browser window or a Git Credential Manager prompt appears the first time: sign in to GitHub and approve.
If it asks for a password in the terminal, GitHub no longer accepts your account password there. Create a Personal Access Token under Settings > Developer settings > Personal access tokens (give it `repo` access) and paste that instead.

### Check it worked
Open `https://github.com/YOUR_USERNAME/TrainRight`. You should see the README with the dashboard image at the top, the pipeline diagram, and the results table.
If images do not show, make sure `reports/figures/dashboard.png`, `reports/figures/pipeline.png` and `docs/er_diagram.png` were committed: `git ls-files reports/figures docs`.

### Polish the repo page
- Click the gear next to **About**: add the description, and topics such as `data-analytics`, `python`, `sql`, `statistics`, `excel`, `streamlit`, `survival-analysis`.
- Pin the repository on your profile (Profile > Customize your pins).

### Updating later
```powershell
git add .
git commit -m "Describe what changed"
git push
```

### Common problems
| Message | Fix |
|---|---|
| `fatal: not a git repository` | you are not in the project folder: `cd C:\Users\HP\TrainRight_unzipped\TrainRight` |
| `Author identity unknown` | run the two `git config --global` lines above |
| `remote origin already exists` | `git remote set-url origin https://github.com/YOUR_USERNAME/TrainRight.git` |
| `Updates were rejected` or `non-fast-forward` | the GitHub repo is not empty. Easiest: delete the repo on GitHub and recreate it empty, then push again |
| `git` is not recognised | Git is not installed, or open a new PowerShell window after installing |
| Push asks for a password | use a Personal Access Token, see above |

---

---

## Part 4: Put the dashboard online (free)

Follow `docs\DEPLOY_STREAMLIT.md`. In short: push to GitHub, open https://share.streamlit.io, sign in with GitHub, **Create app**,
repository `YOUR_USERNAME/TrainRight`, branch `main`, main file `app/streamlit_app.py`, Python 3.12, **Deploy**.
Then save the URL in `docs\app_url.txt`, run `python src\build_readme.py`, and commit and push so the README shows a live-dashboard badge.

---

## Quick reference
```powershell
python -m pip install -r requirements-dev.txt # once
python src\run_pipeline.py                    # run everything
python -m pytest tests                        # check
python -m streamlit run app\streamlit_app.py # dashboard
git add . ; git commit -m "message" ; git push   # publish updates (use ; not &&)
```
