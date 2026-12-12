"""Build the TrainRight Excel MIS workbook (formula-driven, refreshable).

Data sheets hold cleaned values. Every KPI, summary and report sheet is built from
SUMIFS / COUNTIFS / AVERAGEIFS / INDEX-MATCH / IF formulas so the workbook recalculates
when the data sheets are replaced with fresh data of the same layout.

Run:  python src/build_excel_mis.py    (then recalculate with LibreOffice or open in Excel)
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.chart.text import RichText
from openpyxl.drawing.text import CharacterProperties, Font as DFont, Paragraph, ParagraphProperties
from openpyxl.formatting.rule import CellIsRule, ColorScaleRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
RAW = ROOT / "data" / "raw"
OUT = ROOT / "excel" / "TrainRight_MIS.xlsx"

F = "Times New Roman"
NAVY, TEAL, AMBER, RED, LIGHT = "1B2A41", "0F8B8D", "EC9A29", "C8553D", "EEF3F7"
H_FONT = Font(name=F, bold=True, color="FFFFFF", size=10)
H_FILL = PatternFill("solid", fgColor=NAVY)
IN_FONT = Font(name=F, color="0000FF", bold=True)          # editable input cells
IN_FILL = PatternFill("solid", fgColor="FFF8D6")
BASE = Font(name=F, size=10)
BOLD = Font(name=F, size=10, bold=True)
thin = Side(style="thin", color="D0D7DE")
BOX = Border(left=thin, right=thin, top=thin, bottom=thin)

# range extents with headroom so refreshed (longer) data is still covered
N_AUD, N_OPS, N_MOD, N_EMP = 6000, 25000, 4000, 600
CD, OP, CM, EM = "'02_Clean_Data'", "'02b_Clean_Ops_Daily'", "'02c_Clean_Module_Data'", "'03_Employee_Master'"


def rng(sheet, col, n):
    return f"{sheet}!${col}$2:${col}${n}"


def hdr(ws, row, headers, col=1):
    for i, h in enumerate(headers):
        c = ws.cell(row=row, column=col + i, value=h)
        c.font, c.fill, c.border = H_FONT, H_FILL, BOX
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def title(ws, text, sub=None):
    ws["A1"] = text
    ws["A1"].font = Font(name=F, size=16, bold=True, color=NAVY)
    if sub:
        ws["A2"] = sub
        ws["A2"].font = Font(name=F, size=9, italic=True, color="5C6B7A")
    ws.sheet_view.showGridLines = False


def widths(ws, spec):
    for k, v in spec.items():
        ws.column_dimensions[k].width = v


def dump(ws, df, start_row=1, fmts=None):
    """Write a dataframe as values (header + rows)."""
    hdr(ws, start_row, list(df.columns))
    fmts = fmts or {}
    for r, row in enumerate(df.itertuples(index=False), start=start_row + 1):
        for c, v in enumerate(row, 1):
            if isinstance(v, float) and np.isnan(v):
                v = None
            elif isinstance(v, pd.Timestamp):
                v = v.to_pydatetime()
            elif isinstance(v, (np.integer,)):
                v = int(v)
            elif isinstance(v, (np.floating,)):
                v = float(v)
            cell = ws.cell(row=r, column=c, value=v)
            cell.font = BASE
            f = fmts.get(df.columns[c - 1])
            if f:
                cell.number_format = f


def _rich(sz=900, bold=False):
    cp = CharacterProperties(latin=DFont(typeface=F), sz=sz, b=bold)
    return RichText(p=[Paragraph(pPr=ParagraphProperties(defRPr=cp), endParaRPr=cp)])


def style_chart(ch, w=16, h=7.5):
    ch.width, ch.height = w, h
    for ax in (ch.x_axis, ch.y_axis):
        ax.txPr = _rich()
    if ch.legend is not None:
        ch.legend.txPr = _rich()
    if ch.title is not None and getattr(ch.title, "tx", None) is not None and ch.title.tx.rich is not None:
        for para in ch.title.tx.rich.p:
            for run in (para.r or []):
                run.rPr = CharacterProperties(latin=DFont(typeface=F), sz=1200, b=True)
    ch.roundedCorners = False
    if ch.legend is not None:
        ch.legend.overlay = False
    if ch.title is not None:
        ch.title.overlay = False
    ch.x_axis.delete = False
    ch.y_axis.delete = False


def build() -> Path:
    emp = pd.read_csv(PROC / "employees.csv", parse_dates=["joining_date"])
    ef = pd.read_csv(PROC / "employee_features.csv")
    wk = pd.read_csv(PROC / "weekly_employee_metrics.csv", parse_dates=["audit_date"])
    ops = pd.read_csv(PROC / "operational_metrics.csv", parse_dates=["date"])
    tr = pd.read_csv(PROC / "training_records.csv")
    asm = pd.read_csv(PROC / "assessment_scores.csv")
    mods = pd.read_csv(PROC / "training_modules.csv")
    qa = pd.read_csv(PROC / "quality_audits.csv", parse_dates=["audit_date"])
    raw_qa = pd.read_csv(RAW / "quality_audits.csv", dtype=str)

    wb = Workbook()
    from openpyxl.utils.indexed_list import IndexedList
    wb._fonts = IndexedList([Font(name=F, family=1, sz=10)])        # workbook default font = Times New Roman
    wb._named_styles["Normal"].font = Font(name=F, family=1, sz=10)
    ws0 = wb.active; ws0.title = "00_ReadMe"
    names = ["01_Raw_Data", "02_Clean_Data", "02b_Clean_Ops_Daily", "02c_Clean_Module_Data", "03_Employee_Master",
             "04_Training_Summary", "05_Assessment_Analysis", "06_Quality_Analysis", "07_Cohort_Analysis",
             "08_Daily_MIS", "09_Weekly_MIS", "10_Monthly_MIS", "11_Dashboard"]
    S = {n: wb.create_sheet(n) for n in names}

    # ---------------------------------------------------------------- 01 raw
    dump(S["01_Raw_Data"], raw_qa)
    S["01_Raw_Data"].freeze_panes = "A2"
    S["01_Raw_Data"]["N1"] = ("Raw quality_audits export as received (strings, with duplicates, mixed date formats, "
                              "missing and impossible values). Kept unchanged for audit trail. Other raw tables: data/raw/.")
    S["01_Raw_Data"]["N1"].font = Font(name=F, italic=True, size=9)

    # ---------------------------------------------------------------- 02 clean audits
    ws = S["02_Clean_Data"]
    cols = ["audit_id", "employee_id", "week", "audit_date", "audited_tasks", "correct_decisions",
            "err_context", "err_policy", "err_escalation", "err_tool", "err_standards"]
    dump(ws, qa[cols], fmts={"audit_date": "yyyy-mm-dd"})
    hdr(ws, 1, ["Cohort", "Team", "Accuracy %", "Week Start", "Month", "Status"], col=12)
    n = len(qa) + 1
    for r in range(2, n + 1):
        ws[f"L{r}"] = f'=IFERROR(INDEX({EM}!$B$2:$B${N_EMP},MATCH($B{r},{EM}!$A$2:$A${N_EMP},0)),"Unknown")'
        ws[f"M{r}"] = f'=IFERROR(INDEX({EM}!$D$2:$D${N_EMP},MATCH($B{r},{EM}!$A$2:$A${N_EMP},0)),"Unknown")'
        ws[f"N{r}"] = f'=IF(E{r}>0,F{r}/E{r}*100,"")'
        ws[f"O{r}"] = f'=IFERROR(INDEX({EM}!$C$2:$C${N_EMP},MATCH($B{r},{EM}!$A$2:$A${N_EMP},0))+56+(C{r}-1)*7,"")'
        ws[f"P{r}"] = f'=IF(O{r}="","",DATE(YEAR(O{r}),MONTH(O{r}),1))'
        ws[f"Q{r}"] = f'=IF(N{r}="","",IF(N{r}<85,"Low",IF(N{r}<\'11_Dashboard\'!$C$4,"Watch","On target")))'
        ws[f"N{r}"].number_format = "0.0"
        ws[f"O{r}"].number_format = "yyyy-mm-dd"
        ws[f"P{r}"].number_format = "mmm yyyy"
        for c in "LMNOPQ":
            ws[f"{c}{r}"].font = BASE
    ws.freeze_panes = "C2"
    ws.conditional_formatting.add(f"Q2:Q{n}", CellIsRule(operator="equal", formula=['"Low"'], fill=PatternFill("solid", bgColor="F8D0C8")))
    widths(ws, {"A": 10, "B": 11, "D": 12, "L": 8, "M": 17, "O": 12, "P": 10})

    # ---------------------------------------------------------------- 02b ops
    ws = S["02b_Clean_Ops_Daily"]
    o = ops.merge(emp[["employee_id", "cohort"]], on="employee_id")
    o = o[["date", "employee_id", "cohort", "tasks_handled", "avg_handling_time_sec", "tasks_within_sla"]]
    o.columns = ["Date", "Employee", "Cohort", "Tasks", "AHT_sec", "Within_SLA"]
    dump(ws, o.sort_values(["Date", "Employee"]), fmts={"Date": "yyyy-mm-dd"})
    ws.freeze_panes = "A2"

    # ---------------------------------------------------------------- 02c module data
    ws = S["02c_Clean_Module_Data"]
    m = tr.merge(asm[["employee_id", "module_id", "pre_score", "post_score"]], on=["employee_id", "module_id"], how="outer")
    m = m.merge(emp[["employee_id", "cohort"]], on="employee_id")
    m = m[["employee_id", "module_id", "cohort", "status", "time_spent_min", "pre_score", "post_score"]]
    m.columns = ["Employee", "Module", "Cohort", "Status", "Minutes", "Pre", "Post"]
    dump(ws, m.sort_values(["Employee", "Module"]))
    ws.freeze_panes = "A2"

    # ---------------------------------------------------------------- 03 employee master
    ws = S["03_Employee_Master"]
    base = emp[["employee_id", "cohort", "joining_date", "team", "shift", "employment_status"]].copy()
    dump(ws, base, fmts={"joining_date": "yyyy-mm-dd"})
    hdr(ws, 1, ["Avg Pre", "Avg Post", "Gain", "Audited Tasks", "Correct", "Audit Acc %", "Proficient", "Days to Prof",
                "Segment"], col=7)
    prof = ef.set_index("employee_id")
    for r, eid in enumerate(base["employee_id"], start=2):
        ws[f"G{r}"] = f'=IFERROR(AVERAGEIFS({rng(CM,"F",N_MOD)},{rng(CM,"A",N_MOD)},$A{r}),"")'
        ws[f"H{r}"] = f'=IFERROR(AVERAGEIFS({rng(CM,"G",N_MOD)},{rng(CM,"A",N_MOD)},$A{r}),"")'
        ws[f"I{r}"] = f'=IF(AND(ISNUMBER(G{r}),ISNUMBER(H{r})),H{r}-G{r},"")'
        ws[f"J{r}"] = f'=SUMIFS({rng(CD,"E",N_AUD)},{rng(CD,"B",N_AUD)},$A{r})'
        ws[f"K{r}"] = f'=SUMIFS({rng(CD,"F",N_AUD)},{rng(CD,"B",N_AUD)},$A{r})'
        ws[f"L{r}"] = f'=IF(J{r}>0,K{r}/J{r}*100,"")'
        ws[f"M{r}"] = "Yes" if bool(prof.loc[eid, "proficient"]) else "No"
        d = prof.loc[eid, "days_to_prof"]
        ws[f"N{r}"] = None if pd.isna(d) else float(d)
        ws[f"O{r}"] = (f'=IF(OR(H{r}="",L{r}=""),"",IF(H{r}>=MEDIAN($H$2:$H${N_EMP}),'
                       f'IF(L{r}>=MEDIAN($L$2:$L${N_EMP}),"Strong both","Strong score, weak quality"),'
                       f'IF(L{r}>=MEDIAN($L$2:$L${N_EMP}),"Weak score, strong quality","Weak both")))')
        for c, f in zip("GHIJKLMNO", ["0.0", "0.0", "0.0", "#,##0", "#,##0", "0.0", "@", "0", "@"]):
            ws[f"{c}{r}"].font = BASE; ws[f"{c}{r}"].number_format = f
    ws["Q1"] = "Proficient / Days to Prof are written by the Python pipeline (streak rule on weekly data, see docs/kpi_definitions.md)."
    ws["Q1"].font = Font(name=F, italic=True, size=9)
    ws.freeze_panes = "B2"
    widths(ws, {"A": 11, "C": 12, "D": 17, "O": 26})
    ws.auto_filter.ref = f"A1:O{len(base)+1}"
    ws.conditional_formatting.add(f"L2:L{len(base)+1}", ColorScaleRule(start_type="num", start_value=75, start_color="F8D0C8",
                                                                         mid_type="num", mid_value=88, mid_color="FFFFFF",
                                                                         end_type="num", end_value=96, end_color="BFE3DD"))

    # ---------------------------------------------------------------- 04 training summary
    ws = S["04_Training_Summary"]
    title(ws, "Training Summary", "Completion and time on module. Source: 02c_Clean_Module_Data")
    hdr(ws, 4, ["Module ID", "Module", "Category", "Records", "Completed", "Completion %", "Avg minutes"])
    for i, r in enumerate(mods.itertuples(), start=5):
        ws[f"A{i}"], ws[f"B{i}"], ws[f"C{i}"] = r.module_id, r.module_name, r.category
        ws[f"D{i}"] = f'=COUNTIFS({rng(CM,"B",N_MOD)},$A{i},{rng(CM,"D",N_MOD)},"?*")'
        ws[f"E{i}"] = f'=COUNTIFS({rng(CM,"B",N_MOD)},$A{i},{rng(CM,"D",N_MOD)},"Completed")'
        ws[f"F{i}"] = f'=IF(D{i}>0,E{i}/D{i},0)'
        ws[f"G{i}"] = f'=IFERROR(AVERAGEIFS({rng(CM,"E",N_MOD)},{rng(CM,"B",N_MOD)},$A{i}),"")'
        ws[f"F{i}"].number_format = "0.0%"; ws[f"G{i}"].number_format = "0"
    ws["A15"], ws["D15"], ws["E15"], ws["F15"] = "Total", "=SUM(D5:D14)", "=SUM(E5:E14)", "=IF(D15>0,E15/D15,0)"
    ws["F15"].number_format = "0.0%"
    for c in "ABCDEFG":
        ws[f"{c}15"].font = BOLD
    hdr(ws, 18, ["Cohort", "Employees", "Records", "Completed", "Completion %", "All 10 modules done"])
    for i, c in enumerate(["C1", "C2", "C3", "C4"], start=19):
        ws[f"A{i}"] = c
        ws[f"B{i}"] = f'=COUNTIFS({rng(EM,"B",N_EMP)},$A{i})'
        ws[f"C{i}"] = f'=COUNTIFS({rng(CM,"C",N_MOD)},$A{i},{rng(CM,"D",N_MOD)},"?*")'
        ws[f"D{i}"] = f'=COUNTIFS({rng(CM,"C",N_MOD)},$A{i},{rng(CM,"D",N_MOD)},"Completed")'
        ws[f"E{i}"] = f'=IF(C{i}>0,D{i}/C{i},0)'
        ws[f"F{i}"] = f'=IF(B{i}>0,D{i}/(B{i}*10),0)'
        ws[f"E{i}"].number_format = ws[f"F{i}"].number_format = "0.0%"
    ws["A24"] = "Note: column F counts completed modules over the 10 expected per employee, so missing records count as not completed."
    ws["A24"].font = Font(name=F, italic=True, size=9)
    widths(ws, {"A": 11, "B": 32, "C": 14, "D": 10, "E": 11, "F": 13, "G": 13})
    ws.conditional_formatting.add("F5:F14", CellIsRule(operator="lessThan", formula=["0.95"], fill=PatternFill("solid", bgColor="F8D0C8")))
    for rr in range(5, 16):
        for c in "ABCDEFG":
            ws[f"{c}{rr}"].font = BOLD if rr == 15 else BASE

    # ---------------------------------------------------------------- 05 assessment
    ws = S["05_Assessment_Analysis"]
    title(ws, "Assessment Analysis", "Pre/post scores by module and cohort. Pass mark is an input (yellow). Source: 02c_Clean_Module_Data")
    ws["A3"], ws["B3"] = "Pass mark", 70
    ws["A3"].font = BOLD; ws["B3"].font, ws["B3"].fill = IN_FONT, IN_FILL
    hdr(ws, 5, ["Module ID", "Module", "Avg Pre", "Avg Post", "Gain", "Fail Rate %", "Rank (1 = weakest)"])
    for i, r in enumerate(mods.itertuples(), start=6):
        ws[f"A{i}"], ws[f"B{i}"] = r.module_id, r.module_name
        ws[f"C{i}"] = f'=IFERROR(AVERAGEIFS({rng(CM,"F",N_MOD)},{rng(CM,"B",N_MOD)},$A{i}),"")'
        ws[f"D{i}"] = f'=IFERROR(AVERAGEIFS({rng(CM,"G",N_MOD)},{rng(CM,"B",N_MOD)},$A{i}),"")'
        ws[f"E{i}"] = f'=IFERROR(D{i}-C{i},"")'
        ws[f"F{i}"] = (f'=IFERROR(COUNTIFS({rng(CM,"B",N_MOD)},$A{i},{rng(CM,"G",N_MOD)},"<"&$B$3)/'
                       f'COUNTIFS({rng(CM,"B",N_MOD)},$A{i},{rng(CM,"G",N_MOD)},">=0")*100,"")')
        ws[f"G{i}"] = f'=RANK(D{i},$D$6:$D$15,1)'
        for c in "CDEF":
            ws[f"{c}{i}"].number_format = "0.0"
    ws.conditional_formatting.add("D6:D15", ColorScaleRule(start_type="num", start_value=60, start_color="F4B6A8",
                                                           mid_type="num", mid_value=78, mid_color="FFF3C4",
                                                           end_type="num", end_value=92, end_color="BFE3DD"))
    hdr(ws, 18, ["Cohort", "Employees", "Avg Pre", "Avg Post", "Gain", "Gain % of Pre"])
    for i, c in enumerate(["C1", "C2", "C3", "C4"], start=19):
        ws[f"A{i}"] = c
        ws[f"B{i}"] = f'=COUNTIFS({rng(EM,"B",N_EMP)},$A{i})'
        ws[f"C{i}"] = f'=IFERROR(AVERAGEIFS({rng(EM,"G",N_EMP)},{rng(EM,"B",N_EMP)},$A{i}),"")'
        ws[f"D{i}"] = f'=IFERROR(AVERAGEIFS({rng(EM,"H",N_EMP)},{rng(EM,"B",N_EMP)},$A{i}),"")'
        ws[f"E{i}"] = f'=IFERROR(D{i}-C{i},"")'
        ws[f"F{i}"] = f'=IFERROR(E{i}/C{i},"")'
        for c_ in "CDE":
            ws[f"{c_}{i}"].number_format = "0.0"
        ws[f"F{i}"].number_format = "0.0%"
    ws["A24"], ws["B24"] = "Employees with negative overall gain", f'=COUNTIFS({rng(EM,"I",N_EMP)},"<0")'
    ws["A24"].font = BOLD
    widths(ws, {"A": 12, "B": 32, "C": 10, "D": 10, "E": 9, "F": 12, "G": 18})
    ch = BarChart(); ch.type = "bar"; ch.title = "Average post-test score by module"
    ch.add_data(Reference(ws, min_col=4, min_row=5, max_row=15), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=2, min_row=6, max_row=15))
    ch.legend = None; style_chart(ch, 17, 8); ch.series[0].graphicalProperties.solidFill = TEAL
    ws.add_chart(ch, "I5")

    # ---------------------------------------------------------------- 06 quality
    ws = S["06_Quality_Analysis"]
    title(ws, "Quality Analysis", "Audit accuracy trend, error mix and team view. Source: 02_Clean_Data")
    ws["A3"], ws["B3"] = "Accuracy target %", "='11_Dashboard'!C4"
    ws["A3"].font = BOLD
    hdr(ws, 5, ["Week", "Audited", "Correct", "Accuracy %", "Target"])
    for w in range(1, 13):
        r = 5 + w
        ws[f"A{r}"] = w
        ws[f"B{r}"] = f'=SUMIFS({rng(CD,"E",N_AUD)},{rng(CD,"C",N_AUD)},$A{r})'
        ws[f"C{r}"] = f'=SUMIFS({rng(CD,"F",N_AUD)},{rng(CD,"C",N_AUD)},$A{r})'
        ws[f"D{r}"] = f'=IF(B{r}>0,C{r}/B{r}*100,"")'
        ws[f"E{r}"] = "=$B$3"
        ws[f"D{r}"].number_format = "0.0"; ws[f"B{r}"].number_format = ws[f"C{r}"].number_format = "#,##0"
    hdr(ws, 20, ["Error category", "Errors", "Share %", "Linked module"])
    cats = [("Context misjudgment", "G", "M04"), ("Policy misapplication", "H", "M03"), ("Wrong escalation", "I", "M05"),
            ("Tool/workflow error", "J", "M09"), ("Standards lapse", "K", "M06")]
    for i, (name, col, mod) in enumerate(cats, start=21):
        ws[f"A{i}"], ws[f"D{i}"] = name, mod
        ws[f"B{i}"] = f'=SUM({rng(CD,col,N_AUD)})'
        ws[f"C{i}"] = f'=IF(SUM($B$21:$B$25)>0,B{i}/SUM($B$21:$B$25)*100,0)'
        ws[f"C{i}"].number_format = "0.0"; ws[f"B{i}"].number_format = "#,##0"
    hdr(ws, 29, ["Team", "Audited", "Correct", "Accuracy %"])
    for i, t in enumerate(sorted(emp["team"].unique()), start=30):
        ws[f"A{i}"] = t
        ws[f"B{i}"] = f'=SUMIFS({rng(CD,"E",N_AUD)},{rng(CD,"M",N_AUD)},$A{i})'
        ws[f"C{i}"] = f'=SUMIFS({rng(CD,"F",N_AUD)},{rng(CD,"M",N_AUD)},$A{i})'
        ws[f"D{i}"] = f'=IF(B{i}>0,C{i}/B{i}*100,"")'
        ws[f"D{i}"].number_format = "0.0"
    widths(ws, {"A": 24, "B": 12, "C": 12, "D": 14, "E": 10})
    ch = LineChart(); ch.title = "Audit accuracy by week since training ended (%)"
    ch.add_data(Reference(ws, min_col=4, max_col=5, min_row=5, max_row=17), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=1, min_row=6, max_row=17))
    style_chart(ch, 16, 7.5); ch.y_axis.scaling.min = 75; ch.y_axis.scaling.max = 100
    ch.series[0].graphicalProperties.line.solidFill = TEAL; ch.series[1].graphicalProperties.line.solidFill = RED
    ch.series[1].graphicalProperties.line.dashStyle = "dash"; ch.legend.position = "b"
    ws.add_chart(ch, "G5")
    ch = BarChart(); ch.type = "bar"; ch.title = "Errors by category"
    ch.add_data(Reference(ws, min_col=2, min_row=20, max_row=25), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=1, min_row=21, max_row=25))
    ch.legend = None; style_chart(ch, 16, 7); ch.series[0].graphicalProperties.solidFill = AMBER
    ws.add_chart(ch, "G21")

    # ---------------------------------------------------------------- 07 cohort
    ws = S["07_Cohort_Analysis"]
    title(ws, "Cohort Analysis", "One row per onboarding batch. Sources: 02, 02b, 02c, 03")
    hdr(ws, 4, ["Cohort", "Employees", "Avg Pre", "Avg Post", "Gain", "Audit Acc %", "SLA %", "Proficient #",
                "Proficient %", "Avg Days to Prof"])
    for i, c in enumerate(["C1", "C2", "C3", "C4"], start=5):
        ws[f"A{i}"] = c
        ws[f"B{i}"] = f'=COUNTIFS({rng(EM,"B",N_EMP)},$A{i})'
        ws[f"C{i}"] = f'=IFERROR(AVERAGEIFS({rng(EM,"G",N_EMP)},{rng(EM,"B",N_EMP)},$A{i}),"")'
        ws[f"D{i}"] = f'=IFERROR(AVERAGEIFS({rng(EM,"H",N_EMP)},{rng(EM,"B",N_EMP)},$A{i}),"")'
        ws[f"E{i}"] = f'=IFERROR(D{i}-C{i},"")'
        ws[f"F{i}"] = (f'=IFERROR(SUMIFS({rng(CD,"F",N_AUD)},{rng(CD,"L",N_AUD)},$A{i})/'
                       f'SUMIFS({rng(CD,"E",N_AUD)},{rng(CD,"L",N_AUD)},$A{i})*100,"")')
        ws[f"G{i}"] = (f'=IFERROR(SUMIFS({rng(OP,"F",N_OPS)},{rng(OP,"C",N_OPS)},$A{i})/'
                       f'SUMIFS({rng(OP,"D",N_OPS)},{rng(OP,"C",N_OPS)},$A{i})*100,"")')
        ws[f"H{i}"] = f'=COUNTIFS({rng(EM,"B",N_EMP)},$A{i},{rng(EM,"M",N_EMP)},"Yes")'
        ws[f"I{i}"] = f'=IF(B{i}>0,H{i}/B{i},0)'
        ws[f"J{i}"] = f'=IFERROR(AVERAGEIFS({rng(EM,"N",N_EMP)},{rng(EM,"B",N_EMP)},$A{i}),"")'
        for c_ in "CDEFGJ":
            ws[f"{c_}{i}"].number_format = "0.0"
        ws[f"I{i}"].number_format = "0.0%"
    ws["A9"] = "All"
    ws["B9"] = "=SUM(B5:B8)"; ws["H9"] = "=SUM(H5:H8)"; ws["I9"] = "=IF(B9>0,H9/B9,0)"; ws["I9"].number_format = "0.0%"
    for c in "ABHI":
        ws[f"{c}9"].font = BOLD
    ws["A10"] = ("Avg Days to Prof averages only employees who reached proficiency. Employees who have not reached it are right-censored "
                 "and are excluded here, so see the Kaplan-Meier analysis in the report for unbiased medians.")
    ws["A10"].font = Font(name=F, italic=True, size=9)
    hdr(ws, 13, ["Module"] + ["C1", "C2", "C3", "C4"], col=1)
    ws["A12"] = "Average post-test score by cohort and module"; ws["A12"].font = BOLD
    for i, r in enumerate(mods.itertuples(), start=14):
        ws[f"A{i}"] = r.module_id
        for j, c in enumerate(["C1", "C2", "C3", "C4"]):
            col = L(2 + j)
            ws[f"{col}{i}"] = (f'=IFERROR(AVERAGEIFS({rng(CM,"G",N_MOD)},{rng(CM,"B",N_MOD)},$A{i},'
                               f'{rng(CM,"C",N_MOD)},{col}$13),"")')
            ws[f"{col}{i}"].number_format = "0.0"
    ws.conditional_formatting.add("B14:E23", ColorScaleRule(start_type="num", start_value=55, start_color="F4B6A8",
                                                            mid_type="num", mid_value=78, mid_color="FFF3C4",
                                                            end_type="num", end_value=95, end_color="BFE3DD"))
    widths(ws, {"A": 12, **{L(i): 13 for i in range(2, 11)}})
    ch = BarChart(); ch.type = "col"; ch.title = "Proficient % by cohort"
    ch.add_data(Reference(ws, min_col=9, min_row=4, max_row=8), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=1, min_row=5, max_row=8))
    ch.legend = None; style_chart(ch, 12, 7); ch.series[0].graphicalProperties.solidFill = NAVY
    ws.add_chart(ch, "G12")

    # ---------------------------------------------------------------- 08 daily MIS
    ws = S["08_Daily_MIS"]
    title(ws, "Daily MIS", "Pick a cohort and a working day (yellow cells). Everything below recalculates.")
    ws["A4"], ws["B4"] = "Cohort filter", "All"
    ws["A5"], ws["B5"] = "Report date", pd.Timestamp("2026-06-12").to_pydatetime()
    ws["A6"], ws["B6"] = "Cohort criterion (helper)", '=IF($B$4="All","*",$B$4)'
    for c in ("B4", "B5"):
        ws[c].font, ws[c].fill, ws[c].border = IN_FONT, IN_FILL, BOX
    ws["B5"].number_format = "yyyy-mm-dd"
    for r in (4, 5, 6):
        ws[f"A{r}"].font = BOLD
    dv = DataValidation(type="list", formula1='"All,C1,C2,C3,C4"', allow_blank=False); ws.add_data_validation(dv); dv.add("B4")
    dv2 = DataValidation(type="date", operator="between", formula1="46000", formula2="47000", showErrorMessage=True,
                         error="Enter a valid date in 2026"); ws.add_data_validation(dv2); dv2.add("B5")
    hdr(ws, 8, ["KPI", "Report day", "Previous working day", "Change", "Status"])
    D, C_ = rng(OP, "A", N_OPS), rng(OP, "C", N_OPS)
    kp = [("Active employees", f'=COUNTIFS({D},$B$5,{C_},$B$6)', f'=COUNTIFS({D},WORKDAY($B$5,-1),{C_},$B$6)', "0"),
          ("Tasks handled", f'=SUMIFS({rng(OP,"D",N_OPS)},{D},$B$5,{C_},$B$6)', f'=SUMIFS({rng(OP,"D",N_OPS)},{D},WORKDAY($B$5,-1),{C_},$B$6)', "#,##0"),
          ("Tasks within SLA", f'=SUMIFS({rng(OP,"F",N_OPS)},{D},$B$5,{C_},$B$6)', f'=SUMIFS({rng(OP,"F",N_OPS)},{D},WORKDAY($B$5,-1),{C_},$B$6)', "#,##0"),
          ("SLA compliance %", '=IF(B10>0,B11/B10*100,"")', '=IF(C10>0,C11/C10*100,"")', "0.0"),
          ("Avg handling time (sec)", f'=IFERROR(AVERAGEIFS({rng(OP,"E",N_OPS)},{D},$B$5,{C_},$B$6),"")',
           f'=IFERROR(AVERAGEIFS({rng(OP,"E",N_OPS)},{D},WORKDAY($B$5,-1),{C_},$B$6),"")', "0.0"),
          ("Tasks per active employee", '=IF(B9>0,B10/B9,"")', '=IF(C9>0,C10/C9,"")', "0.0")]
    for i, (k, f1, f2, nf) in enumerate(kp, start=9):
        ws[f"A{i}"], ws[f"B{i}"], ws[f"C{i}"] = k, f1, f2
        ws[f"D{i}"] = f'=IF(AND(ISNUMBER(B{i}),ISNUMBER(C{i})),B{i}-C{i},"")'
        for c in "BCD":
            ws[f"{c}{i}"].number_format = nf
    ws["E12"] = '=IF(B12="","No data for this date",IF(B12>=\'11_Dashboard\'!$C$5,"On target",IF(B12>=93,"Watch","Below")))'
    ws["A16"] = "Last 10 working days (ending on report date)"; ws["A16"].font = BOLD
    hdr(ws, 17, ["Date", "Active employees", "Tasks", "SLA %", "Avg handling (sec)"])
    for k in range(10):
        r = 18 + k
        ws[f"A{r}"] = f'=WORKDAY($B$5,-{9-k})'; ws[f"A{r}"].number_format = "yyyy-mm-dd"
        ws[f"B{r}"] = f'=COUNTIFS({D},$A{r},{C_},$B$6)'
        ws[f"C{r}"] = f'=SUMIFS({rng(OP,"D",N_OPS)},{D},$A{r},{C_},$B$6)'
        ws[f"D{r}"] = f'=IF(C{r}>0,SUMIFS({rng(OP,"F",N_OPS)},{D},$A{r},{C_},$B$6)/C{r}*100,"")'
        ws[f"E{r}"] = f'=IFERROR(AVERAGEIFS({rng(OP,"E",N_OPS)},{D},$A{r},{C_},$B$6),"")'
        ws[f"C{r}"].number_format = "#,##0"; ws[f"D{r}"].number_format = ws[f"E{r}"].number_format = "0.0"
    ws.conditional_formatting.add("D18:D27", CellIsRule(operator="lessThan", formula=["93"], fill=PatternFill("solid", bgColor="F8D0C8")))
    ws.conditional_formatting.add("E9:E14", FormulaRule(formula=['E9="Below"'], fill=PatternFill("solid", bgColor="F8D0C8")))
    widths(ws, {"A": 30, "B": 18, "C": 22, "D": 12, "E": 20})
    ch = LineChart(); ch.title = "SLA compliance % (last 10 working days)"
    ch.add_data(Reference(ws, min_col=4, min_row=17, max_row=27), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=1, min_row=18, max_row=27)); ch.legend = None
    style_chart(ch, 15, 7); ch.y_axis.scaling.min = 85; ch.y_axis.scaling.max = 100
    ch.series[0].graphicalProperties.line.solidFill = TEAL
    ws.add_chart(ch, "G4")

    # ---------------------------------------------------------------- 09 weekly MIS
    ws = S["09_Weekly_MIS"]
    title(ws, "Weekly MIS", "Pick a Monday (yellow). Audit accuracy comes from 02_Clean_Data, operations from 02b.")
    ws["A4"], ws["B4"] = "Cohort filter", "All"; ws["A5"], ws["B5"] = "Week starting (Monday)", pd.Timestamp("2026-06-08").to_pydatetime()
    ws["A6"], ws["B6"] = "Cohort criterion (helper)", '=IF($B$4="All","*",$B$4)'
    for c in ("B4", "B5"):
        ws[c].font, ws[c].fill, ws[c].border = IN_FONT, IN_FILL, BOX
    ws["B5"].number_format = "yyyy-mm-dd"
    for r in (4, 5, 6):
        ws[f"A{r}"].font = BOLD
    dv = DataValidation(type="list", formula1='"All,C1,C2,C3,C4"'); ws.add_data_validation(dv); dv.add("B4")
    ws["N3"] = "Week list"; ws["N3"].font = BOLD
    ws["N4"] = pd.Timestamp("2026-03-09").to_pydatetime()
    for r in range(5, 33):
        ws[f"N{r}"] = f"=N{r-1}+7"
    for r in range(4, 33):
        ws[f"N{r}"].number_format = "yyyy-mm-dd"
    dv3 = DataValidation(type="list", formula1="=$N$4:$N$32", allow_blank=False, showErrorMessage=True, error="Pick a Monday from the list")
    ws.add_data_validation(dv3); dv3.add("B5")
    hdr(ws, 8, ["KPI", "This week", "Prior week", "Change", "Flag"])
    D, C_ = rng(OP, "A", N_OPS), rng(OP, "C", N_OPS)
    WS_, COH = rng(CD, "O", N_AUD), rng(CD, "L", N_AUD)

    def ops_sum(col, start):
        return f'SUMIFS({rng(OP,col,N_OPS)},{D},">="&{start},{D},"<="&({start}+6),{C_},$B$6)'

    def aud_sum(col, start):
        return f'SUMIFS({rng(CD,col,N_AUD)},{WS_},{start},{COH},$B$6)'
    rows = [("Tasks handled", f'={ops_sum("D","$B$5")}', f'={ops_sum("D","($B$5-7)")}', "#,##0"),
            ("SLA compliance %", f'=IF(B9>0,{ops_sum("F","$B$5")}/B9*100,"")', f'=IF(C9>0,{ops_sum("F","($B$5-7)")}/C9*100,"")', "0.0"),
            ("Audited tasks", f'={aud_sum("E","$B$5")}', f'={aud_sum("E","($B$5-7)")}', "#,##0"),
            ("Audit accuracy %", f'=IF(B11>0,{aud_sum("F","$B$5")}/B11*100,"")', f'=IF(C11>0,{aud_sum("F","($B$5-7)")}/C11*100,"")', "0.0"),
            ("Employees audited", f'=COUNTIFS({WS_},$B$5,{COH},$B$6)', f'=COUNTIFS({WS_},$B$5-7,{COH},$B$6)', "0"),
            ("Employees flagged Low (<85%)", f'=COUNTIFS({WS_},$B$5,{COH},$B$6,{rng(CD,"Q",N_AUD)},"Low")',
             f'=COUNTIFS({WS_},$B$5-7,{COH},$B$6,{rng(CD,"Q",N_AUD)},"Low")', "0")]
    for i, (k, f1, f2, nf) in enumerate(rows, start=9):
        ws[f"A{i}"], ws[f"B{i}"], ws[f"C{i}"] = k, f1, f2
        ws[f"D{i}"] = f'=IF(AND(ISNUMBER(B{i}),ISNUMBER(C{i})),B{i}-C{i},"")'
        for c in "BCD":
            ws[f"{c}{i}"].number_format = nf
    ws["E10"] = '=IF(B10="","No data",IF(B10<93,"SLA below 93%","OK"))'
    ws["E12"] = '=IF(B12="","No audits",IF(B12<\'11_Dashboard\'!$C$4,"Below target","On target"))'
    ws["E14"] = '=IF(B14>5,"Review exceptions","OK")'
    ws["A17"] = "Trend: eight weeks ending on selected week"; ws["A17"].font = BOLD
    hdr(ws, 18, ["Week starting", "Tasks", "SLA %", "Audit accuracy %"])
    for k in range(8):
        r = 19 + k
        ws[f"A{r}"] = f"=$B$5-{7*(7-k)}"; ws[f"A{r}"].number_format = "yyyy-mm-dd"
        ws[f"B{r}"] = f'={ops_sum("D",f"$A{r}")}'
        ws[f"C{r}"] = f'=IF(B{r}>0,{ops_sum("F",f"$A{r}")}/B{r}*100,"")'
        ws[f"D{r}"] = f'=IF({aud_sum("E",f"$A{r}")}>0,{aud_sum("F",f"$A{r}")}/{aud_sum("E",f"$A{r}")}*100,"")'
        ws[f"B{r}"].number_format = "#,##0"; ws[f"C{r}"].number_format = ws[f"D{r}"].number_format = "0.0"
    ws.conditional_formatting.add("E9:E14", FormulaRule(formula=['OR(E9="SLA below 93%",E9="Below target",E9="Review exceptions")'],
                                                        fill=PatternFill("solid", bgColor="F8D0C8")))
    widths(ws, {"A": 30, "B": 16, "C": 14, "D": 16, "E": 20, "N": 14})
    ch = LineChart(); ch.title = "Weekly audit accuracy % (8 weeks)"
    ch.add_data(Reference(ws, min_col=4, min_row=18, max_row=26), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=1, min_row=19, max_row=26)); ch.legend = None
    style_chart(ch, 15, 7); ch.series[0].graphicalProperties.line.solidFill = NAVY
    ws.add_chart(ch, "G4")

    # ---------------------------------------------------------------- 10 monthly MIS
    ws = S["10_Monthly_MIS"]
    title(ws, "Monthly MIS", "First month is an input (yellow); later months follow with EDATE. Ops by calendar month, audits by month of audit week.")
    ws["A4"], ws["B4"] = "First month", pd.Timestamp("2026-03-01").to_pydatetime()
    ws["B4"].font, ws["B4"].fill, ws["B4"].number_format = IN_FONT, IN_FILL, "mmm yyyy"; ws["A4"].font = BOLD
    hdr(ws, 6, ["Month", "Tasks", "SLA %", "Avg handling (sec)", "Audited tasks", "Audit accuracy %", "Employees audited (audit-weeks)"])
    for k in range(6):
        r = 7 + k
        ws[f"A{r}"] = "=$B$4" if k == 0 else f"=EDATE(A{r-1},1)"
        ws[f"A{r}"].number_format = "mmm yyyy"
        dcr = f'{D},">="&$A{r},{D},"<"&EDATE($A{r},1)'
        ws[f"B{r}"] = f'=SUMIFS({rng(OP,"D",N_OPS)},{dcr})'
        ws[f"C{r}"] = f'=IF(B{r}>0,SUMIFS({rng(OP,"F",N_OPS)},{dcr})/B{r}*100,"")'
        ws[f"D{r}"] = f'=IFERROR(AVERAGEIFS({rng(OP,"E",N_OPS)},{dcr}),"")'
        ws[f"E{r}"] = f'=SUMIFS({rng(CD,"E",N_AUD)},{rng(CD,"P",N_AUD)},$A{r})'
        ws[f"F{r}"] = f'=IF(E{r}>0,SUMIFS({rng(CD,"F",N_AUD)},{rng(CD,"P",N_AUD)},$A{r})/E{r}*100,"")'
        ws[f"G{r}"] = f'=COUNTIFS({rng(CD,"P",N_AUD)},$A{r})'
        for c, nf in zip("BCDEFG", ["#,##0", "0.0", "0.0", "#,##0", "0.0", "#,##0"]):
            ws[f"{c}{r}"].number_format = nf
    ws.conditional_formatting.add("F7:F12", CellIsRule(operator="lessThan", formula=["88"], fill=PatternFill("solid", bgColor="F8D0C8")))
    widths(ws, {"A": 14, "B": 12, "C": 10, "D": 18, "E": 14, "F": 18, "G": 28})
    ch = BarChart(); ch.type = "col"; ch.title = "Tasks handled per month"
    ch.add_data(Reference(ws, min_col=2, min_row=6, max_row=12), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=1, min_row=7, max_row=12)); ch.legend = None
    style_chart(ch, 15, 7); ch.series[0].graphicalProperties.solidFill = TEAL
    ws.add_chart(ch, "A16")
    ch = LineChart(); ch.title = "Audit accuracy % by month"
    ch.add_data(Reference(ws, min_col=6, min_row=6, max_row=12), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=1, min_row=7, max_row=12)); ch.legend = None
    style_chart(ch, 15, 7); ch.series[0].graphicalProperties.line.solidFill = NAVY
    ws.add_chart(ch, "I16")

    # ---------------------------------------------------------------- 11 dashboard
    ws = S["11_Dashboard"]
    title(ws, "TrainRight Dashboard", "SIMULATED data. Targets in yellow are editable and drive flags across the workbook.")
    ws["B4"], ws["C4"] = "Accuracy target %", 90
    ws["B5"], ws["C5"] = "SLA target %", 95
    for c in ("C4", "C5"):
        ws[c].font, ws[c].fill, ws[c].border = IN_FONT, IN_FILL, BOX
    ws["B4"].font = ws["B5"].font = BOLD
    tiles = [("Employees enrolled", f'=COUNTA({rng(EM,"A",N_EMP)})', "0"),
             ("Module completion", "='04_Training_Summary'!F15", "0.0%"),
             ("Avg post-test score", f'=AVERAGE({rng(CM,"G",N_MOD)})', "0.0"),
             ("Audit accuracy %", f'=SUM({rng(CD,"F",N_AUD)})/SUM({rng(CD,"E",N_AUD)})*100', "0.0"),
             ("SLA compliance %", f'=SUM({rng(OP,"F",N_OPS)})/SUM({rng(OP,"D",N_OPS)})*100', "0.0"),
             ("Proficient (% of employees)", "='07_Cohort_Analysis'!I9", "0.0%")]
    for i, (lab, f, nf) in enumerate(tiles):
        col = 2 + i * 2
        ws.merge_cells(start_row=7, start_column=col, end_row=7, end_column=col + 1)
        ws.merge_cells(start_row=8, start_column=col, end_row=9, end_column=col + 1)
        a = ws.cell(row=7, column=col, value=lab)
        a.font = Font(name=F, size=9, bold=True, color="FFFFFF"); a.fill = PatternFill("solid", fgColor=NAVY)
        a.alignment = Alignment(horizontal="center")
        b = ws.cell(row=8, column=col, value=f)
        b.font = Font(name=F, size=20, bold=True, color=TEAL); b.number_format = nf
        b.alignment = Alignment(horizontal="center", vertical="center"); b.fill = PatternFill("solid", fgColor=LIGHT)
        ws.cell(row=7, column=col + 1).fill = PatternFill("solid", fgColor=NAVY)
        ws.cell(row=8, column=col + 1).fill = PatternFill("solid", fgColor=LIGHT)
        ws.cell(row=9, column=col).fill = PatternFill("solid", fgColor=LIGHT)
        ws.cell(row=9, column=col + 1).fill = PatternFill("solid", fgColor=LIGHT)
    ws["B11"] = "Weakest module (lowest avg post score)"; ws["B11"].font = BOLD
    ws["F11"] = "=INDEX('05_Assessment_Analysis'!$B$6:$B$15,MATCH(MIN('05_Assessment_Analysis'!$D$6:$D$15),'05_Assessment_Analysis'!$D$6:$D$15,0))"
    ws["B12"] = "Largest error category"; ws["B12"].font = BOLD
    ws["F12"] = "=INDEX('06_Quality_Analysis'!$A$21:$A$25,MATCH(MAX('06_Quality_Analysis'!$B$21:$B$25),'06_Quality_Analysis'!$B$21:$B$25,0))"
    ws["B13"] = "Cohort with lowest proficient %"; ws["B13"].font = BOLD
    ws["F13"] = "=INDEX('07_Cohort_Analysis'!$A$5:$A$8,MATCH(MIN('07_Cohort_Analysis'!$I$5:$I$8),'07_Cohort_Analysis'!$I$5:$I$8,0))"
    ws["B14"] = "Latest-week accuracy vs target"
    ws["B14"].font = BOLD
    ws["F14"] = ("=IF('06_Quality_Analysis'!D17>=$C$4,\"On target\",\"Below target (\"&TEXT('06_Quality_Analysis'!D17,\"0.0\")&\"%)\")")
    for r in range(11, 15):
        ws[f"F{r}"].font = Font(name=F, bold=True, color=RED)
    widths(ws, {"A": 3, **{L(i): 13 for i in range(2, 14)}})
    for target, anchor, ref in [("05_Assessment_Analysis", "B17", None), ("06_Quality_Analysis", "H17", None)]:
        pass
    ch = BarChart(); ch.type = "bar"; ch.title = "Post-test score by module"
    a5 = S["05_Assessment_Analysis"]
    ch.add_data(Reference(a5, min_col=4, min_row=5, max_row=15), titles_from_data=True)
    ch.set_categories(Reference(a5, min_col=2, min_row=6, max_row=15)); ch.legend = None
    style_chart(ch, 14, 8); ch.series[0].graphicalProperties.solidFill = TEAL
    ws.add_chart(ch, "B17")
    q6 = S["06_Quality_Analysis"]
    ch = LineChart(); ch.title = "Audit accuracy by week (%)"
    ch.add_data(Reference(q6, min_col=4, max_col=5, min_row=5, max_row=17), titles_from_data=True)
    ch.set_categories(Reference(q6, min_col=1, min_row=6, max_row=17))
    style_chart(ch, 14, 8); ch.y_axis.scaling.min = 75; ch.y_axis.scaling.max = 100; ch.legend.position = "b"
    ch.series[0].graphicalProperties.line.solidFill = TEAL; ch.series[1].graphicalProperties.line.solidFill = RED
    ch.series[1].graphicalProperties.line.dashStyle = "dash"
    ws.add_chart(ch, "I17")
    c7 = S["07_Cohort_Analysis"]
    ch = BarChart(); ch.type = "col"; ch.title = "Proficient % by cohort"
    ch.add_data(Reference(c7, min_col=9, min_row=4, max_row=8), titles_from_data=True)
    ch.set_categories(Reference(c7, min_col=1, min_row=5, max_row=8)); ch.legend = None
    style_chart(ch, 14, 8); ch.series[0].graphicalProperties.solidFill = NAVY
    ws.add_chart(ch, "B34")
    ch = BarChart(); ch.type = "bar"; ch.title = "Errors by category"
    ch.add_data(Reference(q6, min_col=2, min_row=20, max_row=25), titles_from_data=True)
    ch.set_categories(Reference(q6, min_col=1, min_row=21, max_row=25)); ch.legend = None
    style_chart(ch, 14, 8); ch.series[0].graphicalProperties.solidFill = AMBER
    ws.add_chart(ch, "I34")

    # ---------------------------------------------------------------- 00 readme
    ws = S["00_ReadMe"] if "00_ReadMe" in S else wb["00_ReadMe"]
    title(ws, "TrainRight MIS workbook", "Training Effectiveness and Quality Analytics. SIMULATED data.")
    lines = [("Sheet guide", None),
             ("01_Raw_Data", "Raw quality audit export, untouched (audit trail)."),
             ("02_Clean_Data", "Cleaned weekly audits. Columns L:Q are formulas (INDEX/MATCH to employee master, accuracy, week start, month, status)."),
             ("02b / 02c", "Cleaned daily operations and employee-module training + assessment data."),
             ("03_Employee_Master", "One row per employee. Score and accuracy columns are formulas. Proficiency columns come from Python."),
             ("04 to 07", "Training, assessment, quality and cohort analysis. All SUMIFS / COUNTIFS / AVERAGEIFS."),
             ("08 / 09 / 10", "Daily, weekly and monthly MIS. Change the yellow selectors to re-run the report."),
             ("11_Dashboard", "Consolidated KPIs. Accuracy and SLA targets in C4:C5 drive flags everywhere."),
             ("", None),
             ("Conventions", None),
             ("Blue text on yellow", "Editable input. Everything else is formula or loaded data."),
             ("Refreshing data", "Replace the values in 02, 02b, 02c and 03 columns A:F. Formula ranges have headroom."),
             ("Lookups", "Built with INDEX/MATCH for compatibility. XLOOKUP is a drop-in alternative in desktop Excel 365."),
             ("Pivot tables", "Not embedded. To add one: click inside 02_Clean_Data, Insert > PivotTable, drag Cohort to Rows, week to Columns, correct_decisions and audited_tasks to Values."),
             ("Assumptions", "Accuracy target 90, SLA target 95, minimum 30 audited tasks per week, 3 consecutive calendar weeks, each eligible and meeting thresholds (docs/kpi_definitions.md).")]
    r = 4
    for a, b in lines:
        ws[f"A{r}"] = a
        ws[f"A{r}"].font = BOLD
        if b:
            ws[f"B{r}"] = b; ws[f"B{r}"].font = BASE
        r += 1
    widths(ws, {"A": 24, "B": 120})

    for w in wb:
        w.sheet_properties.tabColor = {"00": "8D99AE", "01": NAVY, "02": NAVY, "03": NAVY}.get(w.title[:2], TEAL if w.title[:2] != "11" else AMBER)
    from copy import copy
    for w in wb:                                                      # force Times New Roman on every existing cell
        for row in w.iter_rows():
            for c in row:
                if c.font.name != F:
                    f2 = copy(c.font); f2.name = F; c.font = f2
    OUT.parent.mkdir(exist_ok=True)
    wb.save(OUT)
    return OUT


if __name__ == "__main__":
    print(build())
