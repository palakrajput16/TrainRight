"""Draw docs/er_diagram.png (entity relationship diagram) with matplotlib."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

ROOT = Path(__file__).resolve().parents[1]
plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Liberation Serif", "Nimbus Roman", "FreeSerif", "DejaVu Serif"]})

fig, ax = plt.subplots(figsize=(13, 10)); ax.axis("off"); ax.set_xlim(0, 13.4); ax.set_ylim(0, 10.4)
T = {"employees": (5.2, 3.7, ["employee_id PK", "cohort", "joining_date", "team", "shift", "employment_status"]),
     "training_modules": (10.3, 6.2, ["module_id PK", "module_name", "category", "difficulty"]),
     "training_records": (5.2, 7.6, ["employee_id PK FK", "module_id PK FK", "completion_date", "time_spent_min", "status"]),
     "assessment_scores": (10.3, 1.4, ["assessment_id PK", "employee_id FK", "module_id FK", "pre_score", "post_score"]),
     "quality_audits": (0.2, 5.2, ["audit_id PK", "employee_id FK", "week", "audited_tasks", "correct_decisions", "err_* (5 columns)"]),
     "operational_metrics": (0.2, 1.2, ["metric_id PK", "employee_id FK", "date", "tasks_handled", "avg_handling_time_sec", "tasks_within_sla"]),
     "training_interventions": (5.2, 0.1, ["intervention_id PK", "employee_id FK", "intervention_type", "intervention_date", "reason", "trigger_week", "follow_up_date"])}
pos = {}
for n, (x, y, cols) in T.items():
    h, w = 0.38 * (len(cols) + 1), 2.9
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02", fc="#EEF3F7", ec="#1B2A41", lw=1.4))
    ax.add_patch(FancyBboxPatch((x, y + h - 0.38), w, 0.38, boxstyle="round,pad=0.02", fc="#1B2A41", ec="#1B2A41"))
    ax.text(x + w / 2, y + h - 0.19, n, color="white", ha="center", va="center", fontsize=11, fontweight="bold")
    for i, c in enumerate(cols):
        ax.text(x + 0.1, y + h - 0.38 - 0.38 * (i + 0.5), c, fontsize=9.5, va="center")
    pos[n] = (x, y, w, h)


def link(xa, ya, xb, yb):
    ax.annotate("", xy=(xb, yb), xytext=(xa, ya), arrowprops=dict(arrowstyle="->", color="#0F8B8D", lw=1.4))


e, p = pos["employees"], pos
link(p["training_records"][0] + 1.45, p["training_records"][1], e[0] + 1.45, e[1] + e[3])
link(p["quality_audits"][0] + 2.9, p["quality_audits"][1] + 1.0, e[0], e[1] + e[3] - 0.6)
link(p["operational_metrics"][0] + 2.9, p["operational_metrics"][1] + 1.2, e[0], e[1] + 0.4)
link(p["training_interventions"][0] + 1.45, p["training_interventions"][1] + p["training_interventions"][3], e[0] + 1.45, e[1])
link(p["assessment_scores"][0], p["assessment_scores"][1] + 1.3, e[0] + 2.9, e[1] + 0.8)
link(p["training_records"][0] + 2.9, p["training_records"][1] + 1.0, p["training_modules"][0], p["training_modules"][1] + 1.0)
link(p["assessment_scores"][0] + 1.45, p["assessment_scores"][1] + p["assessment_scores"][3], p["training_modules"][0] + 1.45, p["training_modules"][1])
ax.set_title("TrainRight entity relationship diagram (arrows point to the referenced table)", fontweight="bold", fontsize=13)
plt.savefig(ROOT / "docs" / "er_diagram.png", dpi=130, bbox_inches="tight")
print("er_diagram.png written")
