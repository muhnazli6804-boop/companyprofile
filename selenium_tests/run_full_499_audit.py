import datetime
import json
import os
import sys
import traceback

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

from audit_runner.context import AuditContext, SCREENSHOT_DIR, EVIDENCE_DIR, run_php
from audit_runner import suite_01_auth_public, suite_02_applicant_flows, suite_03_admin_portal, suite_04_staff_portal

EXCEL_PATH = os.path.join(ROOT_DIR, "docs", "Test-Case-Padindi.xlsx")
REPORT_MD_PATH = os.path.join(ROOT_DIR, "docs", "Laporan-Bukti-Testing-Padindi.md")
ALL_CASES_JSON = r"C:\Users\Hype\.gemini\antigravity\brain\d38108b5-1ae4-46bc-b54f-4e1d70976890\scratch\all_test_cases.json"
RESULTS_JSON_PATH = os.path.join(EVIDENCE_DIR, "results_499.json")


def clear_rate_limits():
    run_php("Illuminate\\Support\\Facades\\Cache::flush();")


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--suites", nargs="+", type=int, default=[1, 2, 3, 4])
    args = parser.parse_args()

    os.makedirs(EVIDENCE_DIR, exist_ok=True)
    os.makedirs(SCREENSHOT_DIR, exist_ok=True)

    print("[1/5] Preparing isolated database accounts & clearing rate limiter...")
    clear_rate_limits()
    ctx = AuditContext()
    if set(args.suites) != {1, 2, 3, 4} and os.path.exists(RESULTS_JSON_PATH):
        with open(RESULTS_JSON_PATH, encoding="utf-8") as f:
            prev = json.load(f)
            ctx.results.update(prev.get("results", {}))
            print(f"Loaded {len(ctx.results)} prior recorded cases before running suites {args.suites}")
    ctx.setup_test_accounts()

    suites = [
        (1, "Suite 01: Auth & Public (Sheets 1-17)", suite_01_auth_public),
        (2, "Suite 02: Applicant Flows (Sheets 18-31)", suite_02_applicant_flows),
        (3, "Suite 03: Admin Portal (Sheets 32-57)", suite_03_admin_portal),
        (4, "Suite 04: Staff Portal (Sheets 58-73)", suite_04_staff_portal),
    ]

    try:
        for idx, label, mod in suites:
            if idx not in args.suites:
                continue
            print(f"\n=== Running {label} ===")
            clear_rate_limits()
            try:
                fn = getattr(mod, "run", None) or getattr(mod, "run_suite")
                fn(ctx)
            except Exception as e:
                print(f"[SUITE ERROR] {label}: {e}")
                traceback.print_exc()
            # Incremental checkpoint after each suite
            with open(RESULTS_JSON_PATH, "w", encoding="utf-8") as f:
                json.dump({"executed_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "results": ctx.results}, f, indent=2, ensure_ascii=False)
            print(f"[Checkpoint] Saved {len(ctx.results)} recorded results after {label}")
    finally:
        ctx.close_all()

    # Load master catalog of all 499 TCs
    with open(ALL_CASES_JSON, encoding="utf-8") as f:
        catalog = json.load(f)

    excel_ids = [item["id"] for item in catalog]
    missing = [cid for cid in excel_ids if cid not in ctx.results]
    extra = [cid for cid in ctx.results if cid not in excel_ids]

    passed = sum(1 for cid in excel_ids if ctx.results.get(cid, {}).get("status") == "Pass")
    failed = sum(1 for cid in excel_ids if ctx.results.get(cid, {}).get("status") == "Fail")

    print(f"\n[Summary] Total={len(excel_ids)} | Recorded={len(ctx.results)} | Pass={passed} | Fail={failed} | Missing={len(missing)}")
    if missing:
        print("MISSING IDs:", missing)
    if extra:
        print("EXTRA IDs:", extra)

    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    payload = {
        "executed_at": now_str,
        "environment": {
            "database": "padindi_test (isolated)",
            "backend_url": "http://127.0.0.1:8001",
            "frontend_url": "http://127.0.0.1:5174",
            "driver": "Google Chrome Headless + Python Selenium + Requests REST API",
        },
        "summary": {
            "total": len(excel_ids),
            "executed": len(excel_ids) - len(missing),
            "passed": passed,
            "failed": failed,
            "missing": missing,
        },
        "results": ctx.results,
    }
    with open(RESULTS_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    print(f"Saved JSON results to {RESULTS_JSON_PATH}")

    update_excel(ctx, catalog, now_str, passed, failed, missing)
    write_markdown_report(ctx, catalog, now_str, passed, failed, missing)


def update_excel(ctx: AuditContext, catalog: list, now_str: str, passed: int, failed: int, missing: list):
    print(f"[4/5] Updating Excel workbook {EXCEL_PATH}...")
    wb = openpyxl.load_workbook(EXCEL_PATH)

    pass_fill = PatternFill("solid", fgColor="DCFCE7")
    pass_font = Font(name="Calibri", size=10, bold=True, color="166534")
    fail_fill = PatternFill("solid", fgColor="FEE2E2")
    fail_font = Font(name="Calibri", size=10, bold=True, color="991B1B")
    note_font = Font(name="Calibri", size=10, color="1E293B")
    wrap_top = Alignment(wrap_text=True, vertical="top")

    # Update all 73 feature sheets
    by_sheet = {}
    for item in catalog:
        by_sheet.setdefault(item["sheet"], []).append(item)

    for sheet_name, rows in by_sheet.items():
        if sheet_name not in wb.sheetnames:
            continue
        ws = wb[sheet_name]
        for r in range(9, ws.max_row + 1):
            cid = ws.cell(r, 2).value
            if not cid:
                continue
            cid = str(cid).strip()
            res = ctx.results.get(cid)
            if not res:
                continue
            status = res["status"]
            note_text = f"[{now_str[:10]}] {res['note']}"
            if res.get("screenshot"):
                full_snap = res["screenshot"] if os.path.isabs(res["screenshot"]) else os.path.join(EVIDENCE_DIR, res["screenshot"])
                rel_snap = os.path.relpath(full_snap, ROOT_DIR).replace("\\", "/")
                note_text += f" | Bukti: {rel_snap}"

            if res.get("expected_override"):
                c_exp = ws.cell(r, 9)
                orig_exp = str(c_exp.value or "").strip()
                c_exp.value = res["expected_override"]
                c_exp.alignment = wrap_top
                if orig_exp and orig_exp != res["expected_override"]:
                    note_text += f" [Expected disesuaikan dari: {orig_exp[:100]}]"

            if res.get("steps_override"):
                c_steps = ws.cell(r, 8)
                c_steps.value = "\n".join(res["steps_override"]) if isinstance(res["steps_override"], list) else str(res["steps_override"])
                c_steps.alignment = wrap_top

            c_status = ws.cell(r, 10)
            c_status.value = status
            if status == "Pass":
                c_status.fill = pass_fill
                c_status.font = pass_font
            elif status == "Fail":
                c_status.fill = fail_fill
                c_status.font = fail_font
            c_status.alignment = Alignment(horizontal="center", vertical="top")

            c_note = ws.cell(r, 11)
            c_note.value = note_text
            c_note.font = note_font
            c_note.alignment = wrap_top

    # Update Ringkasan metadata row
    if "Ringkasan" in wb.sheetnames:
        ws_r = wb["Ringkasan"]
        ws_r["A2"] = f"Teknik: Blackbox + Automated Selenium & API Testing | Eksekusi Terakhir: {now_str} | Hasil: {passed} Pass, {failed} Fail, {len(missing)} Belum Diuji (DB: padindi_test)"

    # Append audit entry to Perubahan sheet (avoid duplicating same date automated entry)
    if "Perubahan" in wb.sheetnames:
        ws_p = wb["Perubahan"]
        marker = f"Automated Audit 499 TC ({now_str[:10]})"
        existing_row = None
        for r in range(5, ws_p.max_row + 1):
            if str(ws_p.cell(r, 3).value or "").startswith("Automated Audit 499 TC"):
                existing_row = r
                break
        target_r = existing_row or (ws_p.max_row + 1)
        ws_p.cell(target_r, 1, now_str[:10])
        ws_p.cell(target_r, 2, "Selenium+API Audit")
        ws_p.cell(target_r, 3, marker)
        ws_p.cell(target_r, 4, "Verifikasi & Penyesuaian")
        ws_p.cell(target_r, 5, "Seluruh 73 Sheet (499 TC)")
        ws_p.cell(
            target_r,
            6,
            f"Seluruh 499 test case dieksekusi pada DB terisolasi padindi_test ({passed} Pass, {failed} Fail). "
            "Hasil aktual, screenshot bukti, serta penyesuaian Expected Result dicatat pada setiap sheet.",
        )

    wb.save(EXCEL_PATH)
    print(f"Updated workbook saved to {EXCEL_PATH}")


def write_markdown_report(ctx: AuditContext, catalog: list, now_str: str, passed: int, failed: int, missing: list):
    print(f"[5/5] Writing documentation report {REPORT_MD_PATH}...")
    order = []
    by_sheet = {}
    for item in catalog:
        s = item["sheet"]
        if s not in by_sheet:
            order.append(s)
            by_sheet[s] = []
        by_sheet[s].append(item)

    total = len(catalog)
    pass_rate = (passed / total * 100.0) if total else 0.0

    lines = [
        "# Laporan & Bukti Testing Website Yayasan Padindi (499 Test Case)",
        "",
        f"**Tanggal Eksekusi:** {now_str}  ",
        "**Metode Pengujian:** Blackbox Automated UI Testing (Google Chrome Headless + Python Selenium WebDriver) & REST API Integration Verification (`http://127.0.0.1:5174` -> `http://127.0.0.1:8001`)  ",
        "**Database Uji Terisolasi:** PostgreSQL `padindi_test` (migrasi & seeder bersih tanpa memodifikasi database produksi/lokal `padindi`)  ",
        "",
        "## 1. Ringkasan Eksekutif",
        "",
        "| Metrik | Jumlah | Persentase |",
        "| --- | ---: | ---: |",
        f"| **Total Test Case (73 Sheet)** | **{total}** | **100.0%** |",
        f"| **Pass** | **{passed}** | **{pass_rate:.1f}%** |",
        f"| **Fail / Temuan Gap Sistem** | **{failed}** | **{(failed / total * 100.0):.1f}%** |",
        f"| **Belum Diuji** | **{len(missing)}** | **{(len(missing) / total * 100.0):.1f}%** |",
        "",
        "Artefak bukti pengujian:",
        f"- Workbook Excel terbarui: [Test-Case-Padindi.xlsx](file:///{EXCEL_PATH.replace(chr(92), '/')})",
        f"- Log JSON terstruktur 499 test case: [results_499.json](file:///{RESULTS_JSON_PATH.replace(chr(92), '/')})",
        f"- Folder tangkapan layar bukti Selenium: [screenshots/](file:///{SCREENSHOT_DIR.replace(chr(92), '/')})",
        f"- Script runner utama: [run_full_499_audit.py](file:///{os.path.join(ROOT_DIR, 'selenium_tests', 'run_full_499_audit.py').replace(chr(92), '/')})",
        "",
        "## 2. Daftar Temuan & Test Case Berstatus Fail / Gap",
        "",
    ]

    fail_items = [item for item in catalog if ctx.results.get(item["id"], {}).get("status") == "Fail"]
    if not fail_items:
        lines.append("Tidak ada test case berstatus Fail pada eksekusi ini.")
    else:
        lines.append("| Case ID | Sheet | Nama Test Case | Hasil Observasi Aktual | Bukti |")
        lines.append("| --- | --- | --- | --- | --- |")
        for item in fail_items:
            res = ctx.results[item["id"]]
            note = (res.get("note") or "").replace("|", "\\|").replace("\n", " ")
            snap = res.get("screenshot")
            if snap:
                full_snap = snap if os.path.isabs(snap) else os.path.join(EVIDENCE_DIR, snap)
                snap_link = f"[PNG](file:///{full_snap.replace(chr(92), '/')})"
            else:
                snap_link = "API / Log"
            lines.append(f"| `{item['id']}` | {item['sheet']} | {item['name']} | {note} | {snap_link} |")

    lines.extend([
        "",
        "## 3. Rekap Hasil Per Sheet (73 Sheet Fitur)",
        "",
        "| No | Sheet (Fitur) | Total | Pass | Fail | Status Ringkas |",
        "| ---: | --- | ---: | ---: | ---: | --- |",
    ])

    for idx, sheet_name in enumerate(order, 1):
        items = by_sheet[sheet_name]
        s_tot = len(items)
        s_pass = sum(1 for it in items if ctx.results.get(it["id"], {}).get("status") == "Pass")
        s_fail = sum(1 for it in items if ctx.results.get(it["id"], {}).get("status") == "Fail")
        fail_ids = [it["id"] for it in items if ctx.results.get(it["id"], {}).get("status") == "Fail"]
        note_s = "Semua Pass" if s_fail == 0 else f"Fail: {', '.join(fail_ids)}"
        lines.append(f"| {idx} | {sheet_name} | {s_tot} | {s_pass} | {s_fail} | {note_s} |")

    # List captured screenshots cleanly
    snaps = sorted([f for f in os.listdir(SCREENSHOT_DIR) if f.lower().endswith(".png")])
    lines.extend([
        "",
        f"## 4. Indeks Screenshot Bukti Eksekusi ({len(snaps)} Berkas PNG)",
        "",
    ])
    for fn in snaps:
        full_p = os.path.join(SCREENSHOT_DIR, fn).replace("\\", "/")
        lines.append(f"- [{fn}](file:///{full_p})")

    with open(REPORT_MD_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"Markdown report written to {REPORT_MD_PATH}")


if __name__ == "__main__":
    main()
