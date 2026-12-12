# Deploy the dashboard (Streamlit Community Cloud)

Result: a public web address such as `https://trainright.streamlit.app` that anyone can open, no localhost needed. It is free.
The data is synthetic, so a public app is safe.

I cannot do these clicks for you because they need your GitHub and Streamlit logins. Everything the app needs is already in the repo.

## Before you start
1. The project must be on GitHub (see `docs/HOW_TO_RUN_AND_PUBLISH.md`, Part 3).
2. These must be in the repo (they are, unless you changed `.gitignore`): `app/`, `src/`, `data/`, `reports/`, `docs/`, `requirements.txt`, `packages.txt`, `.streamlit/config.toml`.
   Check: `git ls-files app data/processed reports/results.json requirements.txt packages.txt`

## Deploy
1. Open https://share.streamlit.io and sign in with GitHub. Approve access when asked.
2. Click **Create app** (or **New app**), then **Deploy a public app from GitHub**.
3. Fill in:
   - Repository: `YOUR_USERNAME/TrainRight`
   - Branch: `main`
   - Main file path: `app/streamlit_app.py`
   - App URL: pick a name, for example `trainright` (becomes `trainright.streamlit.app`)
4. Click **Advanced settings** and set **Python version** to 3.12 (3.11 also works). No secrets are needed.
5. Click **Deploy**. The first build takes 2 to 5 minutes while it installs `requirements.txt`. You will see a log.
6. When the dashboard appears, check: Overview shows 200 employees, 88.4% audit accuracy, 96.6% completion; picking only C3 in the sidebar changes employees to 50; the Data quality tab says 26 of 26 checks pass.

## Put the link on your repo and README
1. Copy the app address into a new file `docs/app_url.txt` (one line, the URL).
2. Run `python src/build_readme.py` (adds an "Open the live dashboard" badge at the top of the README).
3. Publish the change:
   ```powershell
   git add .
   git commit -m "Add live dashboard link"
   git push
   ```
4. On GitHub, click the gear next to **About** and paste the URL into **Website**.

## Updating later
Every `git push` to `main` redeploys the app automatically. Use the app menu (bottom right, **Manage app**) to reboot or read logs.

## Things to know
- **Sleeping:** free apps go to sleep after a period of no visitors. The first visitor sees a "get this app back up" button and waits about a minute. Open it yourself before showing it to anyone.
- **Private repo:** it works if you grant Streamlit access to private repositories when it asks. Check the current free-tier limits on private apps.
- **Fonts:** the page text is set to Times New Roman in the browser, so it shows Times New Roman on Windows and Mac and a Times-like serif elsewhere. Charts are images drawn on the server with Liberation Serif (installed through `packages.txt`), a metric-compatible lookalike. The interactive tables use Streamlit's built-in serif font because they are drawn on a canvas that CSS cannot restyle.
- **Slim requirements:** the root `requirements.txt` holds only what the app needs. Use `requirements-dev.txt` locally to rebuild the Excel file, PDFs, deck and notebooks.

## If it fails
| Symptom | Fix |
|---|---|
| `ModuleNotFoundError: x` | add `x` to `requirements.txt`, commit, push |
| Page says "Pipeline outputs not found" | `data/processed` or `reports/results.json` is not in the repo. Run `python src/run_pipeline.py`, then `git add -f data reports`, commit, push |
| Build error about Python version | in Manage app > Settings choose Python 3.12 and reboot |
| Charts look sans-serif | `packages.txt` missing or misnamed; it must be in the repo root |
| Stuck on "Your app is in the oven" | wait 5 minutes, then reboot from Manage app |
