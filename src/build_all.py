"""Rebuild everything from scratch: data, cleaning, analysis, Excel MIS, reports, deck, figures, notebooks, README.

    python src/build_all.py                 # everything
    python src/build_all.py --skip-notebooks
Fixed seed, so results are identical on every run.
"""
import argparse
import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent
ROOT = SRC.parent


def run(script: str) -> None:
    print(f"\n=== {script} ===", flush=True)
    r = subprocess.run([sys.executable, str(SRC / script)], cwd=ROOT)
    if r.returncode != 0:
        sys.exit(f"{script} failed (exit {r.returncode})")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--skip-notebooks", action="store_true")
    a = ap.parse_args()
    for s in ["run_pipeline.py", "build_excel_mis.py", "build_dashboard_figures.py", "build_er_diagram.py", "build_reports.py", "build_presentation.py"]:
        run(s)
    if not a.skip_notebooks:
        run("build_notebooks.py")
    run("build_readme.py")
    print("\nAll done. Try:  streamlit run app/streamlit_app.py")
