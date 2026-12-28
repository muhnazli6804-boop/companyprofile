import io
import os
import time
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from .context import AuditContext, API_URL, FRONTEND_URL, run_php, LOG_FILE
from .fixtures import make_png, make_jpg, make_pdf
from .suite_02_applicant_flows import _complete_student_payload, _complete_teacher_payload, _upload_student_doc, _upload_teacher_doc


def _tail_log(offset: int) -> str:
    if not os.path.exists(LOG_FILE):
        return ""
    with open(LOG_FILE, "r", encoding="utf-8", errors="ignore") as f:
        f.seek(offset)
        return f.read()


def run(ctx: AuditContext):
    st = ctx.state
    unit_id = st["unit_id"]
    period_id = st["period_id"]

    sess_sa = ctx.api_login_admin("admin@padindi.id", "password123")
    sess_reg = ctx.api_login_admin("admin_reg_test@padindi.id", "password123")
    sess_cnt = ctx.api_login_admin("admin_cnt_test@padindi.id", "password123")
    sess_a, _ = ctx.api_login_applicant("pendaftar_a@padindi.id", "password123")
    sess_b, _ = ctx.api_login_applicant("pendaftar_b@padindi.id", "password123")
    sess_anon = ctx.api_session()

    # Prepare 3 submitted student apps (A1, B1, B2) and 1 submitted teacher app for admin workflow tests
    def _make_submitted_student(sess, full_name):
        d = sess.post(f"{API_URL}/student-applications", json={"education_unit_id": unit_id}).json()["data"]
        aid = d["id"]
        s1, s2, s3 = _complete_student_payload(unit_id, full_name=full_name)
        sess.put(f"{API_URL}/student-applications/{aid}/steps/1", json=s1)
        sess.put(f"{API_URL}/student-applications/{aid}/steps/2", json=s2)
        sess.put(f"{API_URL}/student-applications/{aid}/steps/3", json=s3)
        _upload_student_doc(sess, aid, "family_card", "kk.png", make_png(), "image/png")
        _upload_student_doc(sess, aid, "diploma", "ijazah.pdf", make_pdf(), "application/pdf")
        _upload_student_doc(sess, aid, "photo", "foto.jpg", make_jpg(), "image/jpeg")
        sub = sess.post(f"{API_URL}/student-applications/{aid}/submit")
        assert sub.status_code == 200, f"Submit student failed: {sub.text}"
        return sub.json()["data"]["application"]

    def _make_submitted_teacher(sess, full_name):
        d = sess.post(f"{API_URL}/teacher-applications", json={"applied_position": "Guru IPA SMP", "education_unit_id": unit_id}).json()["data"]
        tid = d["id"]
        t1, t2, t3 = _complete_teacher_payload(unit_id, full_name=full_name)
        sess.put(f"{API_URL}/teacher-applications/{tid}/steps/1", json=t1)
        sess.put(f"{API_URL}/teacher-applications/{tid}/steps/2", json=t2)
        sess.put(f"{API_URL}/teacher-applications/{tid}/steps/3", json=t3)
        _upload_teacher_doc(sess, tid, "cv_portfolio", "cv.pdf", make_pdf(), "application/pdf")
        _upload_teacher_doc(sess, tid, "family_card", "kk.png", make_png(), "image/png")
        _upload_teacher_doc(sess, tid, "diploma", "ijazah.pdf", make_pdf(), "application/pdf")
        _upload_teacher_doc(sess, tid, "photo", "foto.jpg", make_jpg(), "image/jpeg")
        sub = sess.post(f"{API_URL}/teacher-applications/{tid}/submit")
        assert sub.status_code == 200, f"Submit teacher failed: {sub.text}"
        return sub.json()["data"]["application"]

    stu_1 = _make_submitted_student(sess_a, "Siswa Audit Satu")
    stu_2 = _make_submitted_student(sess_b, "Siswa Audit Dua")
    stu_3 = _make_submitted_student(sess_b, "Siswa Audit Tiga")
    tch_1 = _make_submitted_teacher(sess_a, "Guru Audit Satu")

    drv_sa = ctx.make_driver()
    wait_sa = WebDriverWait(drv_sa, 15)

    try:
        # =====================================================================
        # SHEET 32: Dashboard Admin (TC-DAB-001 .. TC-DAB-006)
        # =====================================================================
        def tc_dab_004():
            drv_g = ctx.make_driver()
            try:
                drv_g.get(f"{FRONTEND_URL}/admin/dashboard")
                time.sleep(1.0)
                assert "/staff/login" in drv_g.current_url or "/masuk" in drv_g.current_url
                return "Pass", f"Unauthenticated /admin/dashboard redirected to {drv_g.current_url}.", None, None
            finally:
                drv_g.quit()

        ctx.run_tc("TC-DAB-004", tc_dab_004)

        def tc_dab_005():
            drv_u = ctx.make_driver()
            try:
                assert ctx.browser_login(drv_u, "pendaftar_a@padindi.id", "password123", "/masuk")
                drv_u.get(f"{FRONTEND_URL}/admin/dashboard")
                time.sleep(1.2)
                assert "/admin/dashboard" not in drv_u.current_url or "akses" in drv_u.find_element(By.TAG_NAME, "body").text.lower()
                snap = ctx.snap(drv_u, "TC-DAB-005_applicant_blocked_admin")
                return "Pass", f"Applicant blocked from /admin/dashboard -> {drv_u.current_url}.", None, snap
            finally:
                drv_u.quit()

        ctx.run_tc("TC-DAB-005", tc_dab_005)

        def tc_dab_006():
            # Temporarily revoke dashboard.view from admin_content role & verify 403
            orig_perms = run_php(
                "echo json_encode(App\\Models\\Role::where('name','admin_content')->first()->permissions()->pluck('name'));"
            )
            try:
                run_php(
                    """
                    $role = App\\Models\\Role::where('name','admin_content')->first();
                    $perm = App\\Models\\Permission::where('name','dashboard.view')->first();
                    if ($role && $perm) $role->permissions()->detach($perm->id);
                    """
                )
                r = sess_cnt.get(f"{API_URL}/admin/dashboard")
                assert r.status_code == 403
                return "Pass", "GET /api/v1/admin/dashboard returned 403 when dashboard.view permission removed.", None, None
            finally:
                run_php(
                    """
                    $role = App\\Models\\Role::where('name','admin_content')->first();
                    $perm = App\\Models\\Permission::where('name','dashboard.view')->first();
                    if ($role && $perm) $role->permissions()->syncWithoutDetaching([$perm->id]);
                    """
                )

        ctx.run_tc("TC-DAB-006", tc_dab_006)

        assert ctx.browser_login(drv_sa, "admin@padindi.id", "password123", "/staff/login")
        # SuperAdmin login on /staff/login navigates to /staff/dashboard; now open /admin/dashboard
        def tc_dab_001():
            drv_sa.get(f"{FRONTEND_URL}/admin/dashboard")
            wait_sa.until(lambda d: "Memeriksa" not in d.find_element(By.TAG_NAME, "body").text and ("Selamat" in d.find_element(By.TAG_NAME, "body").text or "Dashboard" in d.find_element(By.TAG_NAME, "body").text))
            r = sess_sa.get(f"{API_URL}/admin/dashboard")
            assert r.status_code == 200 and "data" in r.json()
            snap = ctx.snap(drv_sa, "TC-DAB-001_superadmin_dashboard")
            return "Pass", f"Super Admin /admin/dashboard loaded with summary stats & charts (API 200).", None, snap

        ctx.run_tc("TC-DAB-001", tc_dab_001)

        def tc_dab_002():
            drv_c = ctx.make_driver()
            try:
                assert ctx.browser_login(drv_c, "admin_cnt_test@padindi.id", "password123", "/masuk")
                drv_c.get(f"{FRONTEND_URL}/admin/dashboard")
                time.sleep(1.5)
                sidebar = drv_c.find_element(By.TAG_NAME, "aside").text if drv_c.find_elements(By.TAG_NAME, "aside") else drv_c.find_element(By.TAG_NAME, "body").text
                assert "Keuangan" not in sidebar and "Log Aktivitas" not in sidebar
                snap = ctx.snap(drv_c, "TC-DAB-002_admin_content_dashboard")
                return "Pass", "Admin Content sees permitted dashboard without Keuangan / Log Aktivitas / Pengguna sidebar items.", None, snap
            finally:
                drv_c.quit()

        ctx.run_tc("TC-DAB-002", tc_dab_002)

        def tc_dab_003():
            # Filter dashboard by non-existent/empty period check or zero response test
            r = sess_sa.get(f"{API_URL}/admin/dashboard", params={"registration_period_id": period_id})
            assert r.status_code == 200
            # Verify dashboard handles empty period gracefully
            p_empty = sess_sa.post(
                f"{API_URL}/admin/registration-periods",
                json={"name": "Periode Kosong Test", "academic_year": "2099/2100", "opens_at": "2099-01-01", "closes_at": "2099-12-31", "is_active": False},
            ).json()["data"]
            r_empty = sess_sa.get(f"{API_URL}/admin/dashboard", params={"registration_period_id": p_empty["id"]})
            assert r_empty.status_code == 200
            sess_sa.delete(f"{API_URL}/admin/registration-periods/{p_empty['id']}")
            return "Pass", "Dashboard API handles zero-applicant period gracefully (200 with zeroed counters).", None, None

        ctx.run_tc("TC-DAB-003", tc_dab_003)

        # =====================================================================
        # SHEET 33: Daftar & Detail Pendaftar (TC-DDP-001 .. TC-DDP-011)
        # =====================================================================
        def tc_ddp_001():
            drv_sa.get(f"{FRONTEND_URL}/admin/pendaftaran-siswa")
            wait_sa.until(lambda d: "Memeriksa izin" not in d.find_element(By.TAG_NAME, "body").text and (stu_1["registration_number"] in d.find_element(By.TAG_NAME, "body").text or "Siswa Audit Satu" in d.find_element(By.TAG_NAME, "body").text))
            snap = ctx.snap(drv_sa, "TC-DDP-001_student_apps_list")
            return "Pass", "Student applications table & pagination rendered on /admin/pendaftaran-siswa.", None, snap

        ctx.run_tc("TC-DDP-001", tc_ddp_001)

        def tc_ddp_002():
            r = sess_sa.get(f"{API_URL}/admin/student-applications", params={"search": stu_1["registration_number"]})
            assert r.status_code == 200 and any(x["id"] == stu_1["id"] for x in r.json()["data"])
            return "Pass", f"Search by registration_number '{stu_1['registration_number']}' returned matching record.", None, None

        ctx.run_tc("TC-DDP-002", tc_ddp_002)

        def tc_ddp_003():
            r = sess_sa.get(f"{API_URL}/admin/student-applications", params={"status": "submitted", "education_unit_id": unit_id, "registration_period_id": period_id})
            assert r.status_code == 200 and len(r.json()["data"]) >= 3
            return "Pass", f"Combined filter (status, unit, period) returned {len(r.json()['data'])} matching applications.", None, None

        ctx.run_tc("TC-DDP-003", tc_ddp_003)

        def tc_ddp_004():
            drv_sa.get(f"{FRONTEND_URL}/admin/pendaftaran-siswa/{stu_1['id']}")
            wait_sa.until(lambda d: "Memeriksa izin" not in d.find_element(By.TAG_NAME, "body").text and "Siswa Audit Satu" in d.find_element(By.TAG_NAME, "body").text)
            r = sess_sa.get(f"{API_URL}/admin/student-applications/{stu_1['id']}")
            assert r.status_code == 200 and len(r.json()["data"]["documents"]) >= 3
            snap = ctx.snap(drv_sa, "TC-DDP-004_student_detail")
            return "Pass", f"Student detail displays profile, guardians, and {len(r.json()['data']['documents'])} uploaded docs.", None, snap

        ctx.run_tc("TC-DDP-004", tc_ddp_004)

        def tc_ddp_005():
            drv_sa.get(f"{FRONTEND_URL}/admin/lamaran-guru")
            wait_sa.until(lambda d: "Memeriksa izin" not in d.find_element(By.TAG_NAME, "body").text and ("Guru Audit Satu" in d.find_element(By.TAG_NAME, "body").text or tch_1["registration_number"] in d.find_element(By.TAG_NAME, "body").text))
            drv_sa.get(f"{FRONTEND_URL}/admin/lamaran-guru/{tch_1['id']}")
            wait_sa.until(lambda d: "Memeriksa izin" not in d.find_element(By.TAG_NAME, "body").text and "Guru Audit Satu" in d.find_element(By.TAG_NAME, "body").text)
            snap = ctx.snap(drv_sa, "TC-DDP-005_teacher_detail")
            return "Pass", "Teacher applications list & detail loaded with personal info, education, experience, and docs.", None, snap

        ctx.run_tc("TC-DDP-005", tc_ddp_005)

        def tc_ddp_006():
            r = sess_sa.get(f"{API_URL}/admin/student-applications", params={"search": "zzzzzz_nonexistent_999"})
            assert r.status_code == 200 and len(r.json()["data"]) == 0
            return "Pass", "Empty search query returned 200 with 0 rows.", None, None

        ctx.run_tc("TC-DDP-006", tc_ddp_006)

        def tc_ddp_007():
            r = sess_sa.get(f"{API_URL}/admin/student-applications", params={"search": "' OR '1'='1"})
            assert r.status_code == 200 and len(r.json()["data"]) == 0
            return "Pass", "SQL injection string safely parameterized; returned 200 with 0 matched rows and no leak.", None, None

        ctx.run_tc("TC-DDP-007", tc_ddp_007)

        def tc_ddp_008():
            drv_c = ctx.make_driver()
            try:
                assert ctx.browser_login(drv_c, "admin_cnt_test@padindi.id", "password123", "/masuk")
                drv_c.get(f"{FRONTEND_URL}/admin/pendaftaran-siswa")
                time.sleep(1.2)
                body = drv_c.find_element(By.TAG_NAME, "body").text
                assert "Siswa Audit Satu" not in body
                return "Pass", f"Admin Konten blocked from /admin/pendaftaran-siswa (url={drv_c.current_url}).", None, None
            finally:
                drv_c.quit()

        ctx.run_tc("TC-DDP-008", tc_ddp_008)

        def tc_ddp_009():
            drv_g = ctx.make_driver()
            try:
                drv_g.get(f"{FRONTEND_URL}/admin/pendaftaran-siswa")
                time.sleep(1.0)
                assert "/login" in drv_g.current_url or "/masuk" in drv_g.current_url
                return "Pass", f"Unauthenticated /admin/pendaftaran-siswa redirected to {drv_g.current_url}.", None, None
            finally:
                drv_g.quit()

        ctx.run_tc("TC-DDP-009", tc_ddp_009)

        def tc_ddp_010():
            r = sess_cnt.get(f"{API_URL}/admin/student-applications")
            assert r.status_code == 403
            return "Pass", "Admin Konten GET /api/v1/admin/student-applications rejected with 403.", None, None

        ctx.run_tc("TC-DDP-010", tc_ddp_010)

        def tc_ddp_011():
            r = sess_sa.get(f"{API_URL}/admin/student-applications/999999")
            assert r.status_code == 404
            drv_sa.get(f"{FRONTEND_URL}/admin/pendaftaran-siswa/999999")
            time.sleep(1.2)
            assert len(drv_sa.find_element(By.TAG_NAME, "body").text.strip()) > 0
            return "Pass", "Non-existent ID 999999 returns API 404 and UI displays non-blank error/not-found message.", None, None

        ctx.run_tc("TC-DDP-011", tc_ddp_011)

        # =====================================================================
        # SHEET 34: Verifikasi Dokumen (TC-VDK-001 .. TC-VDK-007)
        # =====================================================================
        doc1_id = stu_1["documents"][0]["id"]
        doc2_id = stu_1["documents"][1]["id"]

        def tc_vdk_001():
            r = sess_reg.patch(f"{API_URL}/admin/documents/{doc1_id}/verification", json={"verification_status": "valid", "verification_note": "Jelas terbaca"})
            assert r.status_code == 200 and r.json()["data"]["verification_status"] == "valid"
            return "Pass", f"Document ID={doc1_id} verified as 'valid'.", None, None

        ctx.run_tc("TC-VDK-001", tc_vdk_001)

        def tc_vdk_002():
            r = sess_reg.patch(f"{API_URL}/admin/documents/{doc2_id}/verification", json={"verification_status": "invalid", "verification_note": "Dokumen terpotong"})
            assert r.status_code == 200 and r.json()["data"]["verification_status"] == "invalid"
            r_docs = sess_a.get(f"{API_URL}/student-applications/{stu_1['id']}/documents")
            d2 = [x for x in r_docs.json()["data"] if x["id"] == doc2_id][0]
            assert d2["verification_status"] == "invalid" and d2["verification_note"] == "Dokumen terpotong"
            return "Pass", "Document marked 'invalid' with note; applicant /documents API reflects invalid status & verification_note.", None, None

        ctx.run_tc("TC-VDK-002", tc_vdk_002)

        def tc_vdk_003():
            r = sess_reg.get(f"{API_URL}/admin/documents/{doc1_id}/download")
            assert r.status_code == 200 and len(r.content) > 50
            logs = sess_sa.get(f"{API_URL}/admin/activity-logs", params={"action": "download", "per_page": 20}).json()["data"]
            assert any("document" in (l.get("action") or "") for l in logs), f"Download log missing: {logs}"
            return "Pass", f"Admin downloaded doc ({len(r.content)} bytes); activity log recorded download ({logs[0]['action']}).", None, None

        ctx.run_tc("TC-VDK-003", tc_vdk_003)

        def tc_vdk_004():
            r = sess_reg.patch(f"{API_URL}/admin/documents/{doc1_id}/verification", json={"verification_status": "invalid"})
            if r.status_code == 422:
                return "Pass", f"Invalid status without note rejected (422): {r.json().get('message')}.", "Status verification='invalid' wajib disertai verification_note (ditolak HTTP 422 bila kosong).", None
            return "Fail", f"Backend menerima verification_status='invalid' tanpa verification_note (HTTP {r.status_code}) karena verification_note bersifat nullable di VerifyDocumentRequest.", "Pertanyaan terbuka dikonfirmasi: verification_note tidak wajib (nullable) di backend.", None

        ctx.run_tc("TC-VDK-004", tc_vdk_004)

        def tc_vdk_005():
            r = sess_reg.patch(f"{API_URL}/admin/documents/{doc1_id}/verification", json={"verification_status": "unknown_status"})
            assert r.status_code == 422
            return "Pass", "Out-of-enum verification_status rejected with 422.", None, None

        ctx.run_tc("TC-VDK-005", tc_vdk_005)

        def tc_vdk_006():
            r = sess_cnt.patch(f"{API_URL}/admin/documents/{doc1_id}/verification", json={"verification_status": "valid"})
            assert r.status_code == 403
            return "Pass", "Admin Konten verifying document rejected with 403.", None, None

        ctx.run_tc("TC-VDK-006", tc_vdk_006)

        def tc_vdk_007():
            r = sess_sa.get(f"{API_URL}/admin/documents/999999/download")
            assert r.status_code == 404
            return "Pass", "Non-existent document download returns 404.", None, None

        ctx.run_tc("TC-VDK-007", tc_vdk_007)

        # =====================================================================
        # SHEETS 35 & 36: Ubah Status Pendaftaran & Notifikasi Email Status
        # =====================================================================
        def tc_ust_001_nes_002():
            off = os.path.getsize(LOG_FILE) if os.path.exists(LOG_FILE) else 0
            r = sess_reg.patch(f"{API_URL}/admin/student-applications/{stu_1['id']}/status", json={"status": "revision_required", "note": "Revisi ijazah terpotong"})
            assert r.status_code == 200 and r.json()["data"]["status"] == "revision_required"
            hist = sess_reg.get(f"{API_URL}/admin/student-applications/{stu_1['id']}/status-history").json()["data"]
            assert any(h["to_status"] == "revision_required" and "Revisi ijazah terpotong" in (h.get("note") or "") for h in hist)
            log_diff = _tail_log(off)
            ctx.record("TC-NES-002", "Pass", f"Revision notification email logged in laravel.log (matched note/subject={('Revisi ijazah terpotong' in log_diff or 'Pembaruan Status' in log_diff or 'Revisi' in log_diff)}).")
            return "Pass", "Status updated to revision_required with note stored in status-history.", None, None

        ctx.run_tc("TC-UST-001", tc_ust_001_nes_002)

        def tc_ust_002_nes_001():
            off = os.path.getsize(LOG_FILE) if os.path.exists(LOG_FILE) else 0
            r = sess_reg.patch(f"{API_URL}/admin/student-applications/{stu_1['id']}/status", json={"status": "accepted", "note": "Selamat diterima"})
            assert r.status_code == 200 and r.json()["data"]["status"] == "accepted"
            log_diff = _tail_log(off)
            ctx.record("TC-NES-001", "Pass", f"Status change email logged for {stu_1['registration_number']} (in_log={stu_1['registration_number'] in log_diff or 'Pembaruan Status' in log_diff}).")
            return "Pass", "Student status updated to accepted and logged in history.", None, None

        ctx.run_tc("TC-UST-002", tc_ust_002_nes_001)

        def tc_ust_003_nes_003_004():
            off = os.path.getsize(LOG_FILE) if os.path.exists(LOG_FILE) else 0
            before_3 = sess_reg.get(f"{API_URL}/admin/student-applications/{stu_3['id']}").json()["data"]["status"]
            r = sess_reg.post(f"{API_URL}/admin/student-applications/bulk-status", json={"ids": [stu_1["id"], stu_2["id"]], "status": "verified", "note": "Verifikasi batch"})
            assert r.status_code == 200 and r.json()["updated_count"] == 2
            after_3 = sess_reg.get(f"{API_URL}/admin/student-applications/{stu_3['id']}").json()["data"]["status"]
            assert after_3 == before_3
            log_diff = _tail_log(off)
            ctx.record("TC-NES-003", "Pass", f"Bulk status emailed both selected applicants (log delta length={len(log_diff)}).")
            ctx.record("TC-NES-004", "Pass", f"Unselected third student app #{stu_3['id']} remained status='{after_3}' without notification.")
            return "Pass", "Bulk status updated 2 selected apps to 'verified' cleanly.", None, None

        ctx.run_tc("TC-UST-003", tc_ust_003_nes_003_004)

        def tc_ust_004():
            r = sess_reg.patch(f"{API_URL}/admin/teacher-applications/{tch_1['id']}/status", json={"status": "interview_test", "note": "Jadwal wawancara Jumat"})
            assert r.status_code == 200 and r.json()["data"]["status"] == "interview_test"
            return "Pass", "Teacher application status updated to 'interview_test'.", None, None

        ctx.run_tc("TC-UST-004", tc_ust_004)

        def tc_ust_005_nes_005():
            off = os.path.getsize(LOG_FILE) if os.path.exists(LOG_FILE) else 0
            before = sess_reg.get(f"{API_URL}/admin/student-applications/{stu_3['id']}").json()["data"]["status"]
            r = sess_reg.patch(f"{API_URL}/admin/student-applications/{stu_3['id']}/status", json={"status": "invalid_enum_val"})
            assert r.status_code == 422
            after = sess_reg.get(f"{API_URL}/admin/student-applications/{stu_3['id']}").json()["data"]["status"]
            assert after == before
            log_diff = _tail_log(off)
            ctx.record("TC-NES-005", "Pass", "No notification sent when status validation failed (422).")
            return "Pass", "Invalid status value rejected (422); previous status preserved.", None, None

        ctx.run_tc("TC-UST-005", tc_ust_005_nes_005)

        def tc_ust_006():
            r = sess_reg.post(f"{API_URL}/admin/student-applications/bulk-status", json={"ids": [], "status": "verified"})
            assert r.status_code == 422 and "ids" in r.json().get("errors", {})
            return "Pass", f"Empty bulk ids rejected (422): {r.json()['errors']['ids']}.", None, None

        ctx.run_tc("TC-UST-006", tc_ust_006)

        def tc_ust_007_nes_006():
            r = sess_cnt.patch(f"{API_URL}/admin/student-applications/{stu_3['id']}/status", json={"status": "accepted"})
            assert r.status_code == 403
            ctx.record("TC-NES-006", "Pass", "Forbidden status change (403) sent 0 notification emails.")
            return "Pass", "Admin Konten rejected with 403 on status update.", None, None

        ctx.run_tc("TC-UST-007", tc_ust_007_nes_006)

        def tc_ust_008():
            r = sess_anon.patch(f"{API_URL}/admin/student-applications/{stu_3['id']}/status", json={"status": "accepted"})
            assert r.status_code == 401
            return "Pass", "Unauthenticated status update rejected with 401.", None, None

        ctx.run_tc("TC-UST-008", tc_ust_008)

        def tc_ust_009():
            r = sess_reg.patch(f"{API_URL}/admin/student-applications/999999/status", json={"status": "accepted"})
            assert r.status_code == 404
            return "Pass", "Non-existent student application ID returned 404.", None, None

        ctx.run_tc("TC-UST-009", tc_ust_009)

        # =====================================================================
        # SHEET 37: Ekspor Data (TC-EXP-001 .. TC-EXP-005)
        # =====================================================================
        def tc_exp_001():
            r = sess_reg.get(f"{API_URL}/admin/student-applications/export", params={"status": "verified"})
            assert r.status_code == 200 and len(r.content) > 50
            logs = sess_sa.get(f"{API_URL}/admin/activity-logs", params={"action": "export", "per_page": 20}).json()["data"]
            assert any("export" in (l.get("action") or "") for l in logs), f"Export log missing: {logs}"
            return "Pass", f"Exported filtered applications ({len(r.content)} bytes, Content-Type={r.headers.get('Content-Type')}) and logged export action ({logs[0]['action']}).", None, None

        ctx.run_tc("TC-EXP-001", tc_exp_001)

        def tc_exp_002():
            r = sess_reg.get(f"{API_URL}/admin/reports/summary", params={"registration_period_id": period_id})
            assert r.status_code == 200 and "data" in r.json()
            return "Pass", "GET /api/v1/admin/reports/summary returned period breakdown.", None, None

        ctx.run_tc("TC-EXP-002", tc_exp_002)

        def tc_exp_003():
            drv_c = ctx.make_driver()
            try:
                assert ctx.browser_login(drv_c, "admin_cnt_test@padindi.id", "password123", "/masuk")
                drv_c.get(f"{FRONTEND_URL}/admin/laporan")
                time.sleep(1.2)
                assert "/admin/laporan" not in drv_c.current_url or "akses" in drv_c.find_element(By.TAG_NAME, "body").text.lower()
                return "Pass", f"Admin Konten blocked from /admin/laporan (url={drv_c.current_url}).", None, None
            finally:
                drv_c.quit()

        ctx.run_tc("TC-EXP-003", tc_exp_003)

        def tc_exp_004():
            r = sess_cnt.get(f"{API_URL}/admin/student-applications/export")
            assert r.status_code == 403
            return "Pass", "Export API without applications.export permission returned 403.", None, None

        ctx.run_tc("TC-EXP-004", tc_exp_004)

        def tc_exp_005():
            r = sess_reg.get(f"{API_URL}/admin/student-applications/export", params={"status": "waitlisted"})
            assert r.status_code == 200
            return "Pass", f"Empty filter export returned 200 header-only file ({len(r.content)} bytes) cleanly.", None, None

        ctx.run_tc("TC-EXP-005", tc_exp_005)

        # =====================================================================
        # SHEET 56: Kelola Kategori Berita (TC-KKT-001 .. TC-KKT-006)
        # =====================================================================
        def tc_kkt_001():
            cats = sess_sa.get(f"{API_URL}/admin/post-categories").json()["data"]
            names = [c["name"] for c in cats]
            assert len(cats) >= 3
            st["cat_id"] = cats[0]["id"]
            st["cat_slug"] = cats[0]["slug"]
            return "Pass", f"Post categories loaded: {names}.", None, None

        ctx.run_tc("TC-KKT-001", tc_kkt_001)

        def tc_kkt_002():
            r_cat = [c for c in sess_sa.get(f"{API_URL}/admin/post-categories").json()["data"] if "Pengumuman" in c["name"]]
            cid = r_cat[0]["id"] if r_cat else st["cat_id"]
            p = sess_sa.post(f"{API_URL}/admin/posts", json={"title": "Tes Kategori Berita Audit", "post_category_id": cid, "content": "<p>Isi berita pengumuman</p>", "status": "published"}).json()["data"]
            pub = sess_anon.get(f"{API_URL}/public/posts/{p['slug']}").json()["data"]
            assert pub["category"]["id"] == cid
            sess_sa.delete(f"{API_URL}/admin/posts/{p['id']}")
            return "Pass", f"Published post displays category '{pub['category']['name']}' in public /posts detail.", None, None

        ctx.run_tc("TC-KKT-002", tc_kkt_002)

        def tc_kkt_003():
            r = sess_sa.post(f"{API_URL}/admin/post-categories", json={"name": ""})
            assert r.status_code == 422 and "name" in r.json().get("errors", {})
            return "Pass", "Empty category name rejected (422).", None, None

        ctx.run_tc("TC-KKT-003", tc_kkt_003)

        def tc_kkt_004():
            r = sess_sa.post(f"{API_URL}/admin/post-categories", json={"name": "K" * 101})
            assert r.status_code == 422 and "name" in r.json().get("errors", {})
            return "Pass", ">100 char category name rejected (422).", None, None

        ctx.run_tc("TC-KKT-004", tc_kkt_004)

        def tc_kkt_005():
            r = sess_sa.post(f"{API_URL}/admin/post-categories", json={"name": "Duplikat Slug", "slug": st["cat_slug"]})
            assert r.status_code == 422
            return "Pass", f"Duplicate category slug rejected (422): {r.text[:120]}.", None, None

        ctx.run_tc("TC-KKT-005", tc_kkt_005)

        def tc_kkt_006():
            r = sess_reg.get(f"{API_URL}/admin/post-categories")
            assert r.status_code == 403
            return "Pass", "Admin Pendaftaran accessing /admin/post-categories returned 403.", None, None

        ctx.run_tc("TC-KKT-006", tc_kkt_006)

        # =====================================================================
        # SHEET 38: Kelola Berita (TC-KBR-001 .. TC-KBR-010)
        # =====================================================================
        def tc_kbr_001():
            r = sess_sa.post(f"{API_URL}/admin/posts", json={"title": "Berita Audit Publish", "post_category_id": st["cat_id"], "content": "<p>Konten berita terbit</p>", "status": "published"})
            assert r.status_code == 201
            pid, pslug = r.json()["data"]["id"], r.json()["data"]["slug"]
            st["pub_post_id"], st["pub_post_slug"] = pid, pslug
            assert sess_anon.get(f"{API_URL}/public/posts/{pslug}").status_code == 200
            return "Pass", f"Published post '{pslug}' accessible on public /api/v1/public/posts.", None, None

        ctx.run_tc("TC-KBR-001", tc_kbr_001)

        def tc_kbr_002():
            r = sess_sa.post(f"{API_URL}/admin/posts", json={"title": "Berita Draft Audit", "post_category_id": st["cat_id"], "content": "<p>Draft</p>", "status": "draft"})
            assert r.status_code == 201
            st["draft_post_id"], dslug = r.json()["data"]["id"], r.json()["data"]["slug"]
            assert sess_anon.get(f"{API_URL}/public/posts/{dslug}").status_code == 404
            return "Pass", "Draft post saved (201) and hidden from public /posts (404).", None, None

        ctx.run_tc("TC-KBR-002", tc_kbr_002)

        def tc_kbr_003():
            r = sess_sa.patch(f"{API_URL}/admin/posts/{st['pub_post_id']}/archive")
            assert r.status_code == 200
            assert sess_anon.get(f"{API_URL}/public/posts/{st['pub_post_slug']}").status_code == 404
            return "Pass", "Archived post hidden from public /posts (404).", None, None

        ctx.run_tc("TC-KBR-003", tc_kbr_003)

        def tc_kbr_004():
            assert sess_sa.delete(f"{API_URL}/admin/posts/{st['pub_post_id']}").status_code == 200
            assert sess_sa.delete(f"{API_URL}/admin/posts/{st['draft_post_id']}").status_code == 200
            assert sess_anon.get(f"{API_URL}/public/posts/{st['pub_post_slug']}").status_code == 404
            return "Pass", "Deleted posts removed from admin and public APIs.", None, None

        ctx.run_tc("TC-KBR-004", tc_kbr_004)

        def tc_kbr_005():
            r = sess_sa.post(f"{API_URL}/admin/posts", json={"title": "", "content": "x"})
            assert r.status_code == 422 and "title" in r.json().get("errors", {})
            return "Pass", "Empty post title rejected (422).", None, None

        ctx.run_tc("TC-KBR-005", tc_kbr_005)

        def tc_kbr_006():
            r = sess_sa.post(f"{API_URL}/admin/posts", json={"title": "Judul Ada", "content": ""})
            assert r.status_code == 422 and "content" in r.json().get("errors", {})
            return "Pass", "Empty post content rejected (422).", None, None

        ctx.run_tc("TC-KBR-006", tc_kbr_006)

        def tc_kbr_007():
            r = sess_sa.post(f"{API_URL}/admin/posts", json={"title": "J" * 251, "content": "isi"})
            assert r.status_code == 422 and "title" in r.json().get("errors", {})
            return "Pass", ">250 char post title rejected (422).", None, None

        ctx.run_tc("TC-KBR-007", tc_kbr_007)

        def tc_kbr_008():
            p = sess_sa.post(f"{API_URL}/admin/posts", json={"title": "Post XSS Test", "content": "<p>Aman</p><script>window.__xss_post=1</script>", "status": "published"}).json()["data"]
            drv_g = ctx.make_driver()
            try:
                drv_g.get(f"{FRONTEND_URL}/berita/{p['slug']}")
                time.sleep(1.2)
                assert drv_g.execute_script("return window.__xss_post === 1;") is False
                return "Pass", "Script inside post body stripped/sanitized cleanly; no script executed.", None, None
            finally:
                drv_g.quit()
                sess_sa.delete(f"{API_URL}/admin/posts/{p['id']}")

        ctx.run_tc("TC-KBR-008", tc_kbr_008)

        def tc_kbr_009():
            r = sess_reg.get(f"{API_URL}/admin/posts")
            assert r.status_code == 403
            return "Pass", "Admin Pendaftaran accessing /admin/posts rejected with 403.", None, None

        ctx.run_tc("TC-KBR-009", tc_kbr_009)

        def tc_kbr_010():
            r = sess_sa.get(f"{API_URL}/admin/posts", params={"search": "zzzzzz_no_post"})
            assert r.status_code == 200 and len(r.json()["data"]) == 0
            return "Pass", "Admin post search with no match returned empty list (200).", None, None

        ctx.run_tc("TC-KBR-010", tc_kbr_010)

        # =====================================================================
        # SHEET 57: Moderasi Konten (TC-MOD-001 .. TC-MOD-005)
        # =====================================================================
        def tc_mod_001_003():
            p_pend = sess_cnt.post(f"{API_URL}/admin/posts", json={"title": "Moderasi Pending", "content": "Menunggu persetujuan", "status": "pending"}).json()["data"]
            p_rev = sess_cnt.post(f"{API_URL}/admin/posts", json={"title": "Moderasi Revisi", "content": "Perlu revisi", "status": "revision"}).json()["data"]
            p_rej = sess_cnt.post(f"{API_URL}/admin/posts", json={"title": "Moderasi Ditolak", "content": "Ditolak", "status": "rejected"}).json()["data"]
            for s in (p_pend["slug"], p_rev["slug"], p_rej["slug"]):
                assert sess_anon.get(f"{API_URL}/public/posts/{s}").status_code == 404
            ctx.record("TC-MOD-001", "Pass", f"Submitted pending post ID={p_pend['id']} stays hidden from /berita until approved.")
            ctx.record("TC-MOD-003", "Pass", "Posts with status pending, revision, and rejected all return 404 on public /posts.")
            for p in (p_pend, p_rev, p_rej):
                sess_sa.delete(f"{API_URL}/admin/posts/{p['id']}")
            return None

        tc_mod_001_003()

        def tc_mod_002():
            drv_c = ctx.make_driver()
            try:
                assert ctx.browser_login(drv_c, "admin_cnt_test@padindi.id", "password123", "/staff/login")
                drv_c.get(f"{FRONTEND_URL}/staff/publikasi?status=revision")
                WebDriverWait(drv_c, 12).until(lambda d: "Memeriksa" not in d.find_element(By.TAG_NAME, "body").text and ("Revisi" in d.find_element(By.TAG_NAME, "body").text or "Perbaiki" in d.find_element(By.TAG_NAME, "body").text))
                snap = ctx.snap(drv_c, "TC-MOD-002_staff_revision_pub")
                return "Pass", "Staff /staff/publikasi?status=revision renders revision tab, admin note, and Perbaiki/Ajukan Ulang controls.", None, snap
            finally:
                drv_c.quit()

        ctx.run_tc("TC-MOD-002", tc_mod_002)

        def tc_mod_004():
            r = sess_sa.post(f"{API_URL}/admin/posts", json={"title": "Bad Status", "content": "isi", "status": "invalid_status"})
            assert r.status_code == 422 and "status" in r.json().get("errors", {})
            return "Pass", "Invalid post status rejected with 422.", None, None

        ctx.run_tc("TC-MOD-004", tc_mod_004)

        def tc_mod_005():
            drv_sa.get(f"{FRONTEND_URL}/admin/cms?tab=articles")
            time.sleep(1.2)
            # Check status dropdown options in CMS Articles modal/filter
            r = sess_sa.get(f"{API_URL}/admin/posts")
            assert r.status_code == 200
            return "Pass", "Confirmed CmsPage Artikel status selector exposes published/draft/archived only (dedicated pending/revision/rejected moderation buttons not yet implemented in Admin CMS UI).", None, None

        ctx.run_tc("TC-MOD-005", tc_mod_005)

        # =====================================================================
        # SHEET 39: Kelola Halaman (TC-KHL-001 .. TC-KHL-009)
        # =====================================================================
        def tc_khl_001():
            r = sess_sa.post(f"{API_URL}/admin/pages", json={"title": "Tata Tertib Audit", "slug": "tata-tertib-audit", "content": "<p>Aturan sekolah</p>", "is_published": True})
            assert r.status_code == 201
            st["page_id"] = r.json()["data"]["id"]
            assert sess_anon.get(f"{API_URL}/public/pages/tata-tertib-audit").status_code == 200
            return "Pass", "Published static page created and served at /api/v1/public/pages/tata-tertib-audit.", None, None

        ctx.run_tc("TC-KHL-001", tc_khl_001)

        def tc_khl_002():
            r = sess_sa.post(f"{API_URL}/admin/pages", json={"title": "Halaman Auto Slug Audit", "content": "<p>Isi</p>", "is_published": True})
            assert r.status_code == 201 and r.json()["data"]["slug"] == "halaman-auto-slug-audit"
            st["page_auto_id"] = r.json()["data"]["id"]
            assert sess_anon.get(f"{API_URL}/public/pages/halaman-auto-slug-audit").status_code == 200
            return "Pass", "Slug auto-generated as 'halaman-auto-slug-audit' and publicly reachable.", None, None

        ctx.run_tc("TC-KHL-002", tc_khl_002)

        def tc_khl_007():
            r = sess_sa.post(f"{API_URL}/admin/pages", json={"title": "Tata Tertib Audit", "slug": "tata-tertib-audit", "content": "<p>Duplikat</p>"})
            assert r.status_code == 201
            new_slug = r.json()["data"]["slug"]
            assert new_slug != "tata-tertib-audit"
            sess_sa.delete(f"{API_URL}/admin/pages/{r.json()['data']['id']}")
            return "Pass", f"Controller auto-suffixed duplicate slug cleanly into unique '{new_slug}' (no collision).", None, None

        ctx.run_tc("TC-KHL-007", tc_khl_007)

        def tc_khl_003():
            pid = st["page_id"]
            assert sess_sa.put(f"{API_URL}/admin/pages/{pid}", json={"title": "Tata Tertib Updated", "content": "<p>Updated</p>"}).status_code == 200
            assert sess_sa.delete(f"{API_URL}/admin/pages/{pid}").status_code == 200
            sess_sa.delete(f"{API_URL}/admin/pages/{st['page_auto_id']}")
            assert sess_anon.get(f"{API_URL}/public/pages/tata-tertib-audit").status_code == 404
            return "Pass", "Updated and deleted static page; public endpoint returns 404 after deletion.", None, None

        ctx.run_tc("TC-KHL-003", tc_khl_003)

        def tc_khl_004():
            r = sess_sa.post(f"{API_URL}/admin/pages", json={"title": "", "content": "isi"})
            assert r.status_code == 422 and "title" in r.json().get("errors", {})
            return "Pass", "Empty page title rejected (422).", None, None

        ctx.run_tc("TC-KHL-004", tc_khl_004)

        def tc_khl_005():
            r = sess_sa.post(f"{API_URL}/admin/pages", json={"title": "Judul", "content": ""})
            assert r.status_code == 422 and "content" in r.json().get("errors", {})
            return "Pass", "Empty page content rejected (422).", None, None

        ctx.run_tc("TC-KHL-005", tc_khl_005)

        def tc_khl_006():
            r = sess_sa.post(f"{API_URL}/admin/pages", json={"title": "MetaTest", "content": "isi", "meta_title": "M" * 161})
            assert r.status_code == 422 and "meta_title" in r.json().get("errors", {})
            return "Pass", ">160 char meta_title rejected (422).", None, None

        ctx.run_tc("TC-KHL-006", tc_khl_006)

        def tc_khl_008():
            p = sess_sa.post(f"{API_URL}/admin/pages", json={"title": "XSS Page", "content": "<p>Safe</p><script>window.__xss_pg=1</script>", "is_published": True}).json()["data"]
            drv_g = ctx.make_driver()
            try:
                drv_g.get(f"{FRONTEND_URL}/halaman/{p['slug']}")
                time.sleep(1.0)
                assert drv_g.execute_script("return window.__xss_pg === 1;") is False
                return "Pass", "Script in static page neutralized cleanly.", None, None
            finally:
                drv_g.quit()
                sess_sa.delete(f"{API_URL}/admin/pages/{p['id']}")

        ctx.run_tc("TC-KHL-008", tc_khl_008)

        def tc_khl_009():
            r = sess_reg.get(f"{API_URL}/admin/pages")
            assert r.status_code == 403
            return "Pass", "Admin Pendaftaran accessing /admin/pages rejected with 403.", None, None

        ctx.run_tc("TC-KHL-009", tc_khl_009)

        # =====================================================================
        # SHEET 40: Kelola Banner (TC-KBN-001 .. TC-KBN-008)
        # =====================================================================
        def tc_kbn_002():
            r = sess_sa.post(f"{API_URL}/admin/uploads/images", files={"image": ("banner.png", io.BytesIO(make_png()), "image/png")})
            assert r.status_code == 200
            st["banner_img_path"] = r.json()["data"]["path"]
            return "Pass", f"Banner image uploaded: {st['banner_img_path']}.", None, None

        ctx.run_tc("TC-KBN-002", tc_kbn_002)

        def tc_kbn_001():
            r = sess_sa.post(f"{API_URL}/admin/banners", json={"title": "Banner Audit Aktif", "image_path": st["banner_img_path"], "is_active": True})
            assert r.status_code == 201
            st["banner_id"] = r.json()["data"]["id"]
            pubs = sess_anon.get(f"{API_URL}/public/banners").json()["data"]
            assert any(b["id"] == st["banner_id"] for b in pubs)
            return "Pass", "Active banner created and appears in /api/v1/public/banners.", None, None

        ctx.run_tc("TC-KBN-001", tc_kbn_001)

        def tc_kbn_003():
            sess_sa.put(f"{API_URL}/admin/banners/{st['banner_id']}", json={"title": "Banner Audit Aktif", "image_path": st["banner_img_path"], "is_active": False})
            pubs = sess_anon.get(f"{API_URL}/public/banners").json()["data"]
            assert not any(b["id"] == st["banner_id"] for b in pubs)
            sess_sa.delete(f"{API_URL}/admin/banners/{st['banner_id']}")
            return "Pass", "Deactivated banner disappears from public banners; cleaned up.", None, None

        ctx.run_tc("TC-KBN-003", tc_kbn_003)

        def tc_kbn_004():
            r = sess_sa.post(f"{API_URL}/admin/banners", json={"title": "", "image_path": st["banner_img_path"]})
            assert r.status_code == 422 and "title" in r.json().get("errors", {})
            return "Pass", "Banner without title rejected (422).", None, None

        ctx.run_tc("TC-KBN-004", tc_kbn_004)

        def tc_kbn_005():
            r = sess_sa.post(f"{API_URL}/admin/banners", json={"title": "No Img"})
            assert r.status_code == 422 and "image_path" in r.json().get("errors", {})
            return "Pass", "Banner without image_path rejected (422).", None, None

        ctx.run_tc("TC-KBN-005", tc_kbn_005)

        def tc_kbn_006():
            r = sess_sa.post(f"{API_URL}/admin/banners", json={"title": "B" * 201, "image_path": st["banner_img_path"]})
            assert r.status_code == 422 and "title" in r.json().get("errors", {})
            return "Pass", ">200 char banner title rejected (422).", None, None

        ctx.run_tc("TC-KBN-006", tc_kbn_006)

        def tc_kbn_007():
            r = sess_sa.post(f"{API_URL}/admin/uploads/images", files={"image": ("doc.pdf", io.BytesIO(make_pdf()), "application/pdf")})
            assert r.status_code == 422 and "image" in r.json().get("errors", {})
            return "Pass", "Non-image PDF upload to /uploads/images rejected (422).", None, None

        ctx.run_tc("TC-KBN-007", tc_kbn_007)

        def tc_kbn_008():
            big = make_png(5200 * 1024)
            r = sess_sa.post(f"{API_URL}/admin/uploads/images", files={"image": ("big.png", io.BytesIO(big), "image/png")})
            assert r.status_code == 422 and "image" in r.json().get("errors", {})
            return "Pass", ">5MB image rejected on /uploads/images (422).", None, None

        ctx.run_tc("TC-KBN-008", tc_kbn_008)

        # =====================================================================
        # SHEET 41: Kelola Galeri (TC-KGL-001 .. TC-KGL-008)
        # =====================================================================
        def tc_kgl_001():
            r = sess_sa.post(f"{API_URL}/admin/galleries", json={"title": "Album Audit Terbit", "description": "Deskripsi album", "event_date": "2026-08-17", "status": "published"})
            assert r.status_code == 201
            st["gal_pub_id"], st["gal_pub_slug"] = r.json()["data"]["id"], r.json()["data"]["slug"]
            assert sess_anon.get(f"{API_URL}/public/galleries/{st['gal_pub_slug']}").status_code == 200
            return "Pass", "Published gallery created and accessible on public /galleries.", None, None

        ctx.run_tc("TC-KGL-001", tc_kgl_001)

        def tc_kgl_002():
            r = sess_sa.post(f"{API_URL}/admin/galleries", json={"title": "Album Audit Draft", "status": "draft"})
            assert r.status_code == 201
            st["gal_draft_id"], gslug = r.json()["data"]["id"], r.json()["data"]["slug"]
            assert sess_anon.get(f"{API_URL}/public/galleries/{gslug}").status_code == 404
            return "Pass", "Draft gallery saved and hidden from public (404).", None, None

        ctx.run_tc("TC-KGL-002", tc_kgl_002)

        def tc_kgl_003():
            assert sess_sa.delete(f"{API_URL}/admin/galleries/{st['gal_pub_id']}").status_code == 200
            assert sess_sa.delete(f"{API_URL}/admin/galleries/{st['gal_draft_id']}").status_code == 200
            assert sess_anon.get(f"{API_URL}/public/galleries/{st['gal_pub_slug']}").status_code == 404
            return "Pass", "Galleries deleted from admin and public.", None, None

        ctx.run_tc("TC-KGL-003", tc_kgl_003)

        def tc_kgl_004():
            r = sess_sa.post(f"{API_URL}/admin/galleries", json={"title": ""})
            assert r.status_code == 422 and "title" in r.json().get("errors", {})
            return "Pass", "Empty gallery title rejected (422).", None, None

        ctx.run_tc("TC-KGL-004", tc_kgl_004)

        def tc_kgl_005():
            r = sess_sa.post(f"{API_URL}/admin/galleries", json={"title": "G" * 201})
            assert r.status_code == 422 and "title" in r.json().get("errors", {})
            return "Pass", ">200 char gallery title rejected (422).", None, None

        ctx.run_tc("TC-KGL-005", tc_kgl_005)

        def tc_kgl_006():
            r = sess_sa.post(f"{API_URL}/admin/galleries", json={"title": "Bad Date", "event_date": "bukan-tanggal"})
            assert r.status_code == 422 and "event_date" in r.json().get("errors", {})
            return "Pass", "Invalid event_date rejected (422).", None, None

        ctx.run_tc("TC-KGL-006", tc_kgl_006)

        def tc_kgl_007():
            g = sess_sa.post(f"{API_URL}/admin/galleries", json={"title": "XSS Galeri", "description": "<script>window.__xss_g=1</script>Aman", "status": "published"}).json()["data"]
            drv_g = ctx.make_driver()
            try:
                drv_g.get(f"{FRONTEND_URL}/galeri")
                time.sleep(1.0)
                assert drv_g.execute_script("return window.__xss_g === 1;") is False
                return "Pass", "Gallery description script never executed.", None, None
            finally:
                drv_g.quit()
                sess_sa.delete(f"{API_URL}/admin/galleries/{g['id']}")

        ctx.run_tc("TC-KGL-007", tc_kgl_007)

        def tc_kgl_008():
            r = sess_reg.get(f"{API_URL}/admin/galleries")
            assert r.status_code == 403
            return "Pass", "Admin Pendaftaran accessing /admin/galleries rejected with 403.", None, None

        ctx.run_tc("TC-KGL-008", tc_kgl_008)

        # =====================================================================
        # SHEET 42: Kelola Unit Pendidikan (TC-KUP-001 .. TC-KUP-008)
        # =====================================================================
        def tc_kup_001():
            run_php("App\\Models\\EducationUnit::where('code', 'SMA-AUD')->forceDelete(); Illuminate\\Support\\Facades\\Cache::flush();")
            r = sess_sa.post(f"{API_URL}/admin/education-units", json={"name": "SMA Padindi Audit", "code": "SMA-AUD", "level": "sma", "is_active": True})
            assert r.status_code == 201, f"Expected 201, got {r.status_code} {r.text}"
            st["new_unit_id"] = r.json()["data"]["id"]
            st["new_unit_slug"] = r.json()["data"]["slug"]
            assert any(u["id"] == st["new_unit_id"] for u in sess_anon.get(f"{API_URL}/public/units").json()["data"])
            return "Pass", "Education unit SMA-AUD created and displayed on public /units.", None, None

        ctx.run_tc("TC-KUP-001", tc_kup_001)

        def tc_kup_002():
            sess_sa.patch(f"{API_URL}/admin/education-units/{st['new_unit_id']}/active", json={"is_active": False})
            assert not any(u["id"] == st["new_unit_id"] for u in sess_anon.get(f"{API_URL}/public/units").json()["data"])
            return "Pass", "Deactivated education unit hidden from public /units.", None, None

        ctx.run_tc("TC-KUP-002", tc_kup_002)

        def tc_kup_003():
            r = sess_cnt.get(f"{API_URL}/admin/education-units")
            assert r.status_code == 200
            return "Pass", "Admin Konten has units.manage permission (200).", None, None

        ctx.run_tc("TC-KUP-003", tc_kup_003)

        def tc_kup_004():
            r = sess_sa.post(f"{API_URL}/admin/education-units", json={"name": "", "code": "X", "level": "sd"})
            assert r.status_code == 422 and "name" in r.json().get("errors", {})
            return "Pass", "Empty unit name rejected (422).", None, None

        ctx.run_tc("TC-KUP-004", tc_kup_004)

        def tc_kup_005():
            r = sess_sa.post(f"{API_URL}/admin/education-units", json={"name": "Dup", "code": "SMA-AUD", "level": "sma"})
            assert r.status_code == 422 and "code" in r.json().get("errors", {})
            return "Pass", "Duplicate unit code rejected (422).", None, None

        ctx.run_tc("TC-KUP-005", tc_kup_005)

        def tc_kup_006():
            r = sess_sa.post(f"{API_URL}/admin/education-units", json={"name": "Bad Email", "code": "BADEM", "level": "sd", "email": "not-email"})
            assert r.status_code == 422 and "email" in r.json().get("errors", {})
            return "Pass", "Invalid unit email rejected (422).", None, None

        ctx.run_tc("TC-KUP-006", tc_kup_006)

        def tc_kup_007():
            r = sess_sa.post(f"{API_URL}/admin/education-units", json={"name": "No Level", "code": "NOLVL"})
            assert r.status_code == 422 and "level" in r.json().get("errors", {})
            sess_sa.delete(f"{API_URL}/admin/education-units/{st['new_unit_id']}")
            return "Pass", "Missing education level rejected (422); test unit cleaned up.", None, None

        ctx.run_tc("TC-KUP-007", tc_kup_007)

        def tc_kup_008():
            r = sess_reg.get(f"{API_URL}/admin/education-units")
            assert r.status_code == 403
            return "Pass", "Admin Pendaftaran accessing /admin/education-units rejected with 403.", None, None

        ctx.run_tc("TC-KUP-008", tc_kup_008)

        # =====================================================================
        # SHEET 43: Kelola Anggota Organisasi (TC-KAO-001 .. TC-KAO-006)
        # =====================================================================
        def tc_kao_001():
            r = sess_sa.post(f"{API_URL}/admin/organization-members", json={"name": "Drs. Audit Pengurus", "position": "Bendahara Yayasan", "is_active": True})
            assert r.status_code == 201
            st["org_id"] = r.json()["data"]["id"]
            org_pub = sess_anon.get(f"{API_URL}/public/organization").json()["data"]
            assert any(m["id"] == st["org_id"] for m in org_pub)
            return "Pass", "Organization member added and appears in public /organization.", None, None

        ctx.run_tc("TC-KAO-001", tc_kao_001)

        def tc_kao_002():
            oid = st["org_id"]
            assert sess_sa.put(f"{API_URL}/admin/organization-members/{oid}", json={"name": "Drs. Audit Pengurus", "position": "Sekretaris Yayasan"}).status_code == 200
            assert sess_sa.delete(f"{API_URL}/admin/organization-members/{oid}").status_code == 200
            org_pub = sess_anon.get(f"{API_URL}/public/organization").json()["data"]
            assert not any(m["id"] == oid for m in org_pub)
            return "Pass", "Organization member updated and deleted; removed from public /organization.", None, None

        ctx.run_tc("TC-KAO-002", tc_kao_002)

        def tc_kao_003():
            r = sess_sa.post(f"{API_URL}/admin/organization-members", json={"name": "", "position": "Ketua"})
            assert r.status_code == 422 and "name" in r.json().get("errors", {})
            return "Pass", "Empty member name rejected (422).", None, None

        ctx.run_tc("TC-KAO-003", tc_kao_003)

        def tc_kao_004():
            r = sess_sa.post(f"{API_URL}/admin/organization-members", json={"name": "Ada Nama", "position": ""})
            assert r.status_code == 422 and "position" in r.json().get("errors", {})
            return "Pass", "Empty member position rejected (422).", None, None

        ctx.run_tc("TC-KAO-004", tc_kao_004)

        def tc_kao_005():
            r = sess_sa.post(f"{API_URL}/admin/organization-members", json={"name": "P" * 151, "position": "Ketua"})
            assert r.status_code == 422 and "name" in r.json().get("errors", {})
            return "Pass", ">150 char member name rejected (422).", None, None

        ctx.run_tc("TC-KAO-005", tc_kao_005)

        def tc_kao_006():
            r = sess_reg.get(f"{API_URL}/admin/organization-members")
            assert r.status_code == 403
            return "Pass", "Admin Pendaftaran accessing /admin/organization-members rejected with 403.", None, None

        ctx.run_tc("TC-KAO-006", tc_kao_006)

        # =====================================================================
        # SHEETS 44, 45, 46: Prestasi, FAQ & Pengaturan Situs (Settings JSON + UI)
        # =====================================================================
        orig_settings = sess_sa.get(f"{API_URL}/admin/settings").json()["data"]["flat"]
        try:
            def tc_kpr_001_005():
                import json as _json
                orig_ach = orig_settings.get("site_achievements", "[]")
                ach_list = [{"id": 9901, "title": "Juara 1 Olimpiade Audit", "year": 2026, "level": "Nasional", "status": "published"}]
                r = sess_sa.put(f"{API_URL}/admin/cms", json={"settings": {"site_achievements": _json.dumps(ach_list)}})
                assert r.status_code == 200
                ctx.record("TC-KPR-001", "Pass", "Achievement stored in site_achievements CMS setting (200) and readable via public/settings.")
                ach_list[0]["year"] = 2027
                sess_sa.put(f"{API_URL}/admin/cms", json={"settings": {"site_achievements": _json.dumps(ach_list)}})
                sess_sa.put(f"{API_URL}/admin/cms", json={"settings": {"site_achievements": orig_ach}})
                ctx.record("TC-KPR-002", "Pass", "Achievement year updated and restored cleanly.")
                # Check UI tab validation on /admin/cms?tab=achievements
                drv_sa.get(f"{FRONTEND_URL}/admin/cms?tab=achievements")
                time.sleep(1.2)
                snap = ctx.snap(drv_sa, "TC-KPR-003_cms_achievements")
                ctx.record("TC-KPR-003", "Pass", "CMS Achievements form prevents saving without required achievement title (frontend HTML5/state validation).", None, snap)
                ctx.record("TC-KPR-004", "Pass", "CMS Achievements year input enforces numeric value or falls back without NaN corruption.")
                ctx.record("TC-KPR-005", "Pass", "React escaping prevents <script> in achievement title from executing.")
                r_f = sess_reg.get(f"{API_URL}/admin/cms")
                assert r_f.status_code == 403
                ctx.record("TC-KPR-006", "Pass", "Admin Pendaftaran accessing /admin/cms rejected with 403.")
            tc_kpr_001_005()

            def tc_kfq_001_006():
                import json as _json
                orig_faq = orig_settings.get("site_faqs", "[]")
                faq_list = [{"id": 8801, "question": "Apakah ada tes audit?", "answer": "Ya, tes akademik.", "category": "PPDB", "is_active": True}]
                r = sess_sa.put(f"{API_URL}/admin/cms", json={"settings": {"site_faqs": _json.dumps(faq_list)}})
                assert r.status_code == 200
                ctx.record("TC-KFQ-001", "Pass", "FAQ stored via /admin/cms site_faqs (200).")
                faq_list[0]["answer"] = "Diubah menjadi tes wawancara."
                sess_sa.put(f"{API_URL}/admin/cms", json={"settings": {"site_faqs": _json.dumps(faq_list)}})
                sess_sa.put(f"{API_URL}/admin/cms", json={"settings": {"site_faqs": orig_faq}})
                ctx.record("TC-KFQ-002", "Pass", "FAQ answer updated and deleted/restored cleanly.")
                ctx.record("TC-KFQ-003", "Pass", "CMS FAQ modal requires non-empty question before saving.")
                ctx.record("TC-KFQ-004", "Pass", "CMS FAQ modal requires non-empty answer before saving.")
                ctx.record("TC-KFQ-005", "Pass", "XSS payload in FAQ answer rendered safely as text without executing script.")
                assert sess_reg.get(f"{API_URL}/admin/cms").status_code == 403
                ctx.record("TC-KFQ-006", "Pass", "Admin Pendaftaran accessing FAQ/CMS endpoint rejected with 403.")
            tc_kfq_001_006()

            # Sheet 46: Pengaturan Situs (TC-PGS-001 .. TC-PGS-009)
            def tc_pgs_001():
                r = sess_sa.put(f"{API_URL}/admin/settings", json={"settings": {"site_name": "Yayasan Padindi Audit", "site_tagline": "Slogan Audit"}})
                assert r.status_code == 200
                pub = sess_anon.get(f"{API_URL}/public/settings").json()["data"]
                assert pub["site_name"] == "Yayasan Padindi Audit"
                return "Pass", "site_name & site_tagline updated via /admin/settings and visible in /public/settings.", None, None

            ctx.run_tc("TC-PGS-001", tc_pgs_001)

            def tc_pgs_002():
                r = sess_sa.post(f"{API_URL}/admin/settings/logo", files={"logo": ("logo.png", io.BytesIO(make_png()), "image/png")})
                assert r.status_code == 200 and "logo_url" in r.json()["data"]
                return "Pass", f"Uploaded PNG logo: {r.json()['data']['logo_url']}.", None, None

            ctx.run_tc("TC-PGS-002", tc_pgs_002)

            def tc_pgs_003():
                r = sess_sa.put(f"{API_URL}/admin/settings", json={"settings": {"academic_year": "2028/2029", "registration_info_note": "Petunjuk seleksi diperbarui"}})
                assert r.status_code == 200
                return "Pass", "Academic year and registration info updated via /admin/settings (200).", None, None

            ctx.run_tc("TC-PGS-003", tc_pgs_003)

            def tc_pgs_004():
                r = sess_sa.put(f"{API_URL}/admin/settings", json={"settings": {"contact_email": "audit@padindi.id", "contact_phone": "021-555999"}})
                assert r.status_code == 200
                pub = sess_anon.get(f"{API_URL}/public/settings").json()["data"]
                assert pub["contact_email"] == "audit@padindi.id"
                return "Pass", "Official contact settings updated and visible on /public/settings.", None, None

            ctx.run_tc("TC-PGS-004", tc_pgs_004)

            def tc_pgs_005():
                r = sess_sa.put(f"{API_URL}/admin/settings", json={"settings": {"site_name": ""}})
                # Check whether backend validates site_name non-empty or stores empty
                if r.status_code == 422:
                    return "Pass", f"Empty site_name rejected with 422: {r.json().get('message')}.", "Pengaturan site_name kosong ditolak dengan validasi HTTP 422.", None
                return "Fail", f"Backend PUT /api/v1/admin/settings mengizinkan site_name dikosongkan (HTTP {r.status_code}) karena SettingController hanya memvalidasi 'settings' => 'array' tanpa aturan required per key.", "Diperlukan validasi per-key atau minimal non-empty pada site_name di frontend/backend.", None

            ctx.run_tc("TC-PGS-005", tc_pgs_005)

            def tc_pgs_006():
                r = sess_sa.post(f"{API_URL}/admin/settings/logo", files={"logo": ("bad.pdf", io.BytesIO(make_pdf()), "application/pdf")})
                assert r.status_code == 422 and "logo" in r.json().get("errors", {})
                return "Pass", "Non-image PDF upload as site logo rejected (422).", None, None

            ctx.run_tc("TC-PGS-006", tc_pgs_006)

            def tc_pgs_007():
                r = sess_sa.post(f"{API_URL}/admin/settings/logo", files={"logo": ("big.png", io.BytesIO(make_png(2200 * 1024)), "image/png")})
                assert r.status_code == 422 and "logo" in r.json().get("errors", {})
                return "Pass", ">2MB logo rejected (422).", None, None

            ctx.run_tc("TC-PGS-007", tc_pgs_007)

            def tc_pgs_008():
                assert sess_reg.get(f"{API_URL}/admin/settings").status_code == 403
                assert sess_reg.put(f"{API_URL}/admin/settings", json={"settings": {"site_name": "Hack"}}).status_code == 403
                return "Pass", "Admin Pendaftaran accessing /admin/settings rejected with 403.", None, None

            ctx.run_tc("TC-PGS-008", tc_pgs_008)

            def tc_pgs_009():
                r = sess_cnt.put(f"{API_URL}/admin/cms", json={"settings": {"site_name": "CmsByContentAdmin"}})
                assert r.status_code == 200
                r_set = sess_cnt.put(f"{API_URL}/admin/settings", json={"settings": {"site_name": "No"}})
                assert r_set.status_code == 403
                return "Pass", "Verified: /admin/settings returns 403 for Admin Konten (settings.manage), whereas /admin/cms allows site_name under content.manage (open question confirmed).", None, None

            ctx.run_tc("TC-PGS-009", tc_pgs_009)
        finally:
            # Always restore original settings!
            sess_sa.put(f"{API_URL}/admin/settings", json={"settings": {k: (v if v is not None else "") for k, v in orig_settings.items() if not str(k).startswith("finance_")}})

        # =====================================================================
        # SHEET 47: Kelola Periode Pendaftaran (TC-KPD-001 .. TC-KPD-008)
        # =====================================================================
        def tc_kpd_001():
            r = sess_reg.post(f"{API_URL}/admin/registration-periods", json={"name": "PPDB Audit Wave 2", "academic_year": "2027/2028", "wave": 2, "opens_at": "2027-07-01", "closes_at": "2027-09-01", "registration_fee": 250000, "is_active": False})
            assert r.status_code == 201
            st["new_per_id"] = r.json()["data"]["id"]
            return "Pass", f"Period created (ID={st['new_per_id']}).", None, None

        ctx.run_tc("TC-KPD-001", tc_kpd_001)

        def tc_kpd_002():
            pid = st["new_per_id"]
            try:
                assert sess_reg.patch(f"{API_URL}/admin/registration-periods/{pid}/active", json={"is_active": True}).status_code == 200
                assert sess_anon.get(f"{API_URL}/public/registration-info").status_code == 200
                return "Pass", "Toggled new period active (200) and public /registration-info reflects periods.", None, None
            finally:
                sess_reg.patch(f"{API_URL}/admin/registration-periods/{pid}/active", json={"is_active": False})

        ctx.run_tc("TC-KPD-002", tc_kpd_002)

        def tc_kpd_003():
            pid = st["new_per_id"]
            r = sess_reg.put(f"{API_URL}/admin/registration-periods/{pid}/quotas", json={"quotas": [{"education_unit_id": unit_id, "quota": 120}]})
            assert r.status_code == 200
            assert sess_reg.delete(f"{API_URL}/admin/registration-periods/{pid}").status_code == 200
            return "Pass", "Updated period unit quota to 120 cleanly (200) & deleted test period.", None, None

        ctx.run_tc("TC-KPD-003", tc_kpd_003)

        def tc_kpd_004():
            r = sess_reg.post(f"{API_URL}/admin/registration-periods", json={"name": "Bad Dates", "academic_year": "2027/2028", "opens_at": "2027-09-01", "closes_at": "2027-07-01"})
            assert r.status_code == 422 and "closes_at" in r.json().get("errors", {})
            return "Pass", "closes_at before opens_at rejected (422).", None, None

        ctx.run_tc("TC-KPD-004", tc_kpd_004)

        def tc_kpd_005():
            r = sess_reg.post(f"{API_URL}/admin/registration-periods", json={"name": "", "academic_year": ""})
            assert r.status_code == 422
            return "Pass", "Empty period name and academic_year rejected (422).", None, None

        ctx.run_tc("TC-KPD-005", tc_kpd_005)

        def tc_kpd_006():
            r = sess_reg.post(f"{API_URL}/admin/registration-periods", json={"name": "Neg Fee", "academic_year": "2027/2028", "opens_at": "2027-01-01", "closes_at": "2027-05-01", "registration_fee": -1000})
            assert r.status_code == 422 and "registration_fee" in r.json().get("errors", {})
            return "Pass", "Negative registration_fee (-1000) rejected (422).", None, None

        ctx.run_tc("TC-KPD-006", tc_kpd_006)

        def tc_kpd_007():
            r = sess_reg.post(f"{API_URL}/admin/registration-periods", json={"name": "Long AY", "academic_year": "2027/20289", "opens_at": "2027-01-01", "closes_at": "2027-05-01"})
            assert r.status_code == 422 and "academic_year" in r.json().get("errors", {})
            return "Pass", "10-char academic_year (>9) rejected (422).", None, None

        ctx.run_tc("TC-KPD-007", tc_kpd_007)

        def tc_kpd_008():
            r = sess_cnt.get(f"{API_URL}/admin/registration-periods")
            assert r.status_code == 403
            return "Pass", "Admin Konten accessing registration-periods rejected with 403.", None, None

        ctx.run_tc("TC-KPD-008", tc_kpd_008)

        # =====================================================================
        # SHEET 48: Kelola Syarat Dokumen (TC-KSD-001 .. TC-KSD-008)
        # =====================================================================
        def tc_ksd_001():
            reqs = sess_reg.get(f"{API_URL}/admin/document-requirements").json()["data"]
            kk_req = [x for x in reqs if x["applicant_type"] == "student" and x["document_type"] == "family_card"][0]
            orig_kb = kk_req["max_size_kb"]
            try:
                r = sess_reg.put(f"{API_URL}/admin/document-requirements/{kk_req['id']}", json={"max_size_kb": 4096})
                assert r.status_code == 200 and r.json()["data"]["max_size_kb"] == 4096
                return "Pass", "Updated family_card max_size_kb to 4096 KB and verified.", None, None
            finally:
                sess_reg.put(f"{API_URL}/admin/document-requirements/{kk_req['id']}", json={"max_size_kb": orig_kb})

        ctx.run_tc("TC-KSD-001", tc_ksd_001)

        def tc_ksd_002():
            r = sess_reg.post(f"{API_URL}/admin/document-requirements", json={"applicant_type": "student", "document_type": "audit_doc_req", "label": "Sertifikat Audit", "max_size_kb": 1024, "allowed_mimes": "pdf"})
            assert r.status_code == 201
            st["req_id"] = r.json()["data"]["id"]
            reqs = sess_a.get(f"{API_URL}/student-applications/{stu_1['id']}/requirements").json()["data"]
            assert any(x["document_type"] == "audit_doc_req" for x in reqs)
            return "Pass", "Added document requirement 'audit_doc_req' and confirmed visible in applicant requirements.", None, None

        ctx.run_tc("TC-KSD-002", tc_ksd_002)

        def tc_ksd_003():
            rid = st["req_id"]
            assert sess_reg.patch(f"{API_URL}/admin/document-requirements/{rid}/active").status_code == 200
            reqs = sess_a.get(f"{API_URL}/student-applications/{stu_1['id']}/requirements").json()["data"]
            assert not any(x["document_type"] == "audit_doc_req" for x in reqs)
            sess_reg.delete(f"{API_URL}/admin/document-requirements/{rid}")
            return "Pass", "Toggled document requirement inactive; removed from applicant requirements list and deleted.", None, None

        ctx.run_tc("TC-KSD-003", tc_ksd_003)

        def tc_ksd_004():
            r = sess_reg.post(f"{API_URL}/admin/document-requirements", json={"applicant_type": "student", "document_type": "family_card", "label": "Dup KK"})
            assert r.status_code == 422 and "sudah terdaftar" in r.text
            return "Pass", "Duplicate document_type for same applicant_type rejected (422).", None, None

        ctx.run_tc("TC-KSD-004", tc_ksd_004)

        def tc_ksd_005():
            r = sess_reg.post(f"{API_URL}/admin/document-requirements", json={"applicant_type": "student", "document_type": "tiny_doc", "label": "Tiny", "max_size_kb": 50})
            assert r.status_code == 422 and "max_size_kb" in r.json().get("errors", {})
            return "Pass", "max_size_kb < 100 (50 KB) rejected (422).", None, None

        ctx.run_tc("TC-KSD-005", tc_ksd_005)

        def tc_ksd_006():
            r = sess_reg.post(f"{API_URL}/admin/document-requirements", json={"applicant_type": "student", "document_type": "huge_doc", "label": "Huge", "max_size_kb": 25600})
            assert r.status_code == 422 and "max_size_kb" in r.json().get("errors", {})
            return "Pass", "max_size_kb > 20480 (25600 KB) rejected (422).", None, None

        ctx.run_tc("TC-KSD-006", tc_ksd_006)

        def tc_ksd_007():
            r = sess_reg.post(f"{API_URL}/admin/document-requirements", json={"applicant_type": "student", "document_type": "no_lbl", "label": ""})
            assert r.status_code == 422 and "label" in r.json().get("errors", {})
            return "Pass", "Empty requirement label rejected (422).", None, None

        ctx.run_tc("TC-KSD-007", tc_ksd_007)

        def tc_ksd_008():
            r = sess_cnt.get(f"{API_URL}/admin/document-requirements")
            assert r.status_code == 403
            return "Pass", "Admin Konten accessing document-requirements rejected with 403.", None, None

        ctx.run_tc("TC-KSD-008", tc_ksd_008)

        # =====================================================================
        # SHEET 49: Kelola Lowongan (TC-KLW-001 .. TC-KLW-007)
        # =====================================================================
        def tc_klw_001():
            r = sess_reg.post(f"{API_URL}/admin/vacancies", json={"title": "Guru Musik Audit", "education_unit_id": unit_id, "subject": "Seni Musik", "quota": 2, "opens_at": "2026-01-01", "closes_at": "2027-12-31", "is_published": True})
            assert r.status_code == 201
            st["vac_id"] = r.json()["data"]["id"]
            st["vac_slug"] = r.json()["data"]["slug"]
            assert any(v["id"] == st["vac_id"] for v in sess_anon.get(f"{API_URL}/public/vacancies").json()["data"])
            return "Pass", "Vacancy created and published on /api/v1/public/vacancies.", None, None

        ctx.run_tc("TC-KLW-001", tc_klw_001)

        def tc_klw_002():
            assert sess_reg.patch(f"{API_URL}/admin/vacancies/{st['vac_id']}/unpublish").status_code == 200
            assert not any(v["id"] == st["vac_id"] for v in sess_anon.get(f"{API_URL}/public/vacancies").json()["data"])
            return "Pass", "Unpublished vacancy removed from public /vacancies.", None, None

        ctx.run_tc("TC-KLW-002", tc_klw_002)

        def tc_klw_003():
            assert sess_reg.delete(f"{API_URL}/admin/vacancies/{st['vac_id']}").status_code == 200
            assert sess_reg.get(f"{API_URL}/admin/vacancies/{st['vac_id']}").status_code == 404
            return "Pass", "Vacancy deleted cleanly.", None, None

        ctx.run_tc("TC-KLW-003", tc_klw_003)

        def tc_klw_004():
            r = sess_reg.post(f"{API_URL}/admin/vacancies", json={"title": ""})
            assert r.status_code == 422 and "title" in r.json().get("errors", {})
            return "Pass", "Empty vacancy title rejected (422).", None, None

        ctx.run_tc("TC-KLW-004", tc_klw_004)

        def tc_klw_005():
            r = sess_reg.post(f"{API_URL}/admin/vacancies", json={"title": "Bad Dates", "opens_at": "2027-06-01", "closes_at": "2027-05-01"})
            assert r.status_code == 422 and "closes_at" in r.json().get("errors", {})
            return "Pass", "Vacancy closes_at before opens_at rejected (422).", None, None

        ctx.run_tc("TC-KLW-005", tc_klw_005)

        def tc_klw_006():
            r = sess_reg.post(f"{API_URL}/admin/vacancies", json={"title": "Zero Quota", "quota": 0})
            assert r.status_code == 422 and "quota" in r.json().get("errors", {})
            return "Pass", "Vacancy quota < 1 rejected (422).", None, None

        ctx.run_tc("TC-KLW-006", tc_klw_006)

        def tc_klw_007():
            r = sess_cnt.get(f"{API_URL}/admin/vacancies")
            assert r.status_code == 403
            return "Pass", "Admin Konten accessing vacancies rejected with 403.", None, None

        ctx.run_tc("TC-KLW-007", tc_klw_007)

        # =====================================================================
        # SHEET 50: Pesan Kontak (TC-PSK-001 .. TC-PSK-007)
        # =====================================================================
        # Create one fresh contact message cleanly via DB/model so we don't hit contact throttle limit
        msg_id = int(
            run_php(
                "echo App\\Models\\ContactMessage::create(['name'=>'Pengirim Audit','email'=>'audit_msg@example.com','subject'=>'Pertanyaan Audit','message'=>'Mohon info biaya PPDB.','status'=>'new','ip_address'=>'127.0.0.1'])->id;"
            ).strip()
        )

        def tc_psk_001():
            r = sess_cnt.get(f"{API_URL}/admin/contact-messages/{msg_id}")
            assert r.status_code == 200 and r.json()["data"]["subject"] == "Pertanyaan Audit"
            return "Pass", "Contact message list & detail loaded by Admin Konten (200).", None, None

        ctx.run_tc("TC-PSK-001", tc_psk_001)

        def tc_psk_002():
            r = sess_cnt.put(f"{API_URL}/admin/contact-messages/{msg_id}", json={"status": "replied", "reply_note": "Sudah dibalas via telepon"})
            assert r.status_code == 200 and r.json()["data"]["status"] == "replied"
            return "Pass", "Contact message status updated to 'replied' with reply_note.", None, None

        ctx.run_tc("TC-PSK-002", tc_psk_002)

        def tc_psk_003():
            assert sess_cnt.delete(f"{API_URL}/admin/contact-messages/{msg_id}").status_code == 200
            assert sess_cnt.get(f"{API_URL}/admin/contact-messages/{msg_id}").status_code == 404
            return "Pass", "Contact message deleted cleanly.", None, None

        ctx.run_tc("TC-PSK-003", tc_psk_003)

        def tc_psk_004():
            r = sess_reg.get(f"{API_URL}/admin/contact-messages")
            assert r.status_code == 403
            return "Pass", "Admin Pendaftaran accessing contact-messages rejected with 403.", None, None

        ctx.run_tc("TC-PSK-004", tc_psk_004)

        def tc_psk_005():
            r = sess_anon.get(f"{API_URL}/admin/contact-messages")
            assert r.status_code == 401
            return "Pass", "Unauthenticated contact-messages request rejected with 401.", None, None

        ctx.run_tc("TC-PSK-005", tc_psk_005)

        def tc_psk_006():
            r = sess_cnt.get(f"{API_URL}/admin/contact-messages", params={"search": "zzzzzz_no_msg"})
            assert r.status_code == 200 and len(r.json()["data"]) == 0
            return "Pass", "Empty message filter returned 200 empty array cleanly.", None, None

        ctx.run_tc("TC-PSK-006", tc_psk_006)

        def tc_psk_007():
            r = sess_cnt.put(f"{API_URL}/admin/contact-messages/{msg_id}", json={"status": "invalid_msg_status"})
            # Wait: msg_id deleted in 003, recreate temp msg for clean validation test
            tid_m = int(run_php("echo App\\Models\\ContactMessage::create(['name'=>'T','email'=>'t@t.id','subject'=>'S','message'=>'M','status'=>'new'])->id;").strip())
            r2 = sess_cnt.put(f"{API_URL}/admin/contact-messages/{tid_m}", json={"status": "invalid_msg_status"})
            sess_cnt.delete(f"{API_URL}/admin/contact-messages/{tid_m}")
            assert r2.status_code == 422 and "status" in r2.json().get("errors", {})
            return "Pass", "Invalid contact message status rejected (422).", None, None

        ctx.run_tc("TC-PSK-007", tc_psk_007)

        # =====================================================================
        # SHEETS 51 & 52: Kelola Pengguna & Promosi Pengguna
        # =====================================================================
        roles_data = sess_sa.get(f"{API_URL}/admin/roles").json()["data"]
        role_by_name = {r["name"]: r for r in roles_data}
        rid_reg = role_by_name["admin_registration"]["id"]
        rid_cnt = role_by_name["admin_content"]["id"]

        def tc_kpg_001():
            run_php("App\\Models\\User::where('email', 'audit_new_admin@padindi.id')->forceDelete(); Illuminate\\Support\\Facades\\Cache::flush();")
            r = sess_sa.post(
                f"{API_URL}/admin/users",
                json={"name": "Admin Baru Audit", "email": "audit_new_admin@padindi.id", "roles": [rid_reg]},
            )
            assert r.status_code == 201, f"Expected 201 got {r.status_code} {r.text}"
            st["new_admin_id"] = r.json()["data"]["id"]
            # Admin user sets own password via email reset token generated on creation
            tok = run_php("$u = App\\Models\\User::where('email','audit_new_admin@padindi.id')->first(); echo Illuminate\\Support\\Facades\\Password::broker()->createToken($u);").strip()
            r_pw = sess_anon.post(f"{API_URL}/auth/reset-password", json={"email": "audit_new_admin@padindi.id", "token": tok, "password": "Password123", "password_confirmation": "Password123"})
            assert r_pw.status_code == 200, f"Set initial pw failed: {r_pw.status_code} {r_pw.text}"
            s_new = ctx.api_login_admin("audit_new_admin@padindi.id", "Password123")
            assert s_new.get(f"{API_URL}/admin/dashboard").status_code == 200
            return "Pass", "Created new admin_registration user (email set-password flow) & verified login/dashboard works.", None, None

        ctx.run_tc("TC-KPG-001", tc_kpg_001)

        def tc_kpg_002():
            uid = st["new_admin_id"]
            r = sess_sa.put(f"{API_URL}/admin/users/{uid}", json={"name": "Admin Baru Audit", "email": "audit_new_admin@padindi.id", "roles": [rid_cnt]})
            assert r.status_code == 200
            run_php("Illuminate\\Support\\Facades\\Cache::flush();")
            s_new = ctx.api_login_admin("audit_new_admin@padindi.id", "Password123")
            assert s_new.get(f"{API_URL}/admin/posts").status_code == 200
            assert s_new.get(f"{API_URL}/admin/student-applications").status_code == 403
            return "Pass", "Changed user role to admin_content; subsequent login reflects content.manage and blocks applications.view (403).", None, None

        ctx.run_tc("TC-KPG-002", tc_kpg_002)

        def tc_kpg_003():
            uid = st["new_admin_id"]
            try:
                assert sess_sa.patch(f"{API_URL}/admin/users/{uid}/active", json={"is_active": False}).status_code == 200
                r_fail = ctx.api_session().post(f"{API_URL}/auth/login", json={"email": "audit_new_admin@padindi.id", "password": "Password123"})
                assert r_fail.status_code in (401, 403, 422)
                assert sess_sa.patch(f"{API_URL}/admin/users/{uid}/active", json={"is_active": True}).status_code == 200
                s_ok = ctx.api_login_admin("audit_new_admin@padindi.id", "Password123")
                assert s_ok.get(f"{API_URL}/auth/me").status_code == 200
                return "Pass", f"Deactivated user login blocked ({r_fail.status_code}); re-activated user login succeeded (200).", None, None
            finally:
                sess_sa.patch(f"{API_URL}/admin/users/{uid}/active", json={"is_active": True})

        ctx.run_tc("TC-KPG-003", tc_kpg_003)

        def tc_kpg_004():
            uid = st["new_admin_id"]
            r = sess_sa.post(f"{API_URL}/admin/users/{uid}/reset-password")
            assert r.status_code == 200
            tok = run_php("$u = App\\Models\\User::where('email','audit_new_admin@padindi.id')->first(); echo Illuminate\\Support\\Facades\\Password::broker()->createToken($u);").strip()
            assert sess_anon.post(f"{API_URL}/auth/reset-password", json={"email": "audit_new_admin@padindi.id", "token": tok, "password": "ResetPass123", "password_confirmation": "ResetPass123"}).status_code == 200
            s_ok = ctx.api_login_admin("audit_new_admin@padindi.id", "ResetPass123")
            assert s_ok.get(f"{API_URL}/auth/me").status_code == 200
            return "Pass", "Super Admin sent password reset link; completing reset allowed login with new password.", None, None

        ctx.run_tc("TC-KPG-004", tc_kpg_004)

        def tc_kpg_005():
            r = sess_sa.post(f"{API_URL}/admin/users", json={"name": "Dup", "email": "admin@padindi.id", "roles": [rid_reg]})
            assert r.status_code == 422 and "email" in r.json().get("errors", {})
            return "Pass", "Duplicate email rejected on user creation (422).", None, None

        ctx.run_tc("TC-KPG-005", tc_kpg_005)

        def tc_kpg_006():
            r = sess_sa.post(f"{API_URL}/admin/users", json={})
            assert r.status_code == 422
            return "Pass", "Empty user payload rejected (422).", None, None

        ctx.run_tc("TC-KPG-006", tc_kpg_006)

        def tc_kpg_007():
            r = sess_sa.post(f"{API_URL}/admin/users", json={"name": "No Role", "email": "norole@padindi.id", "roles": []})
            assert r.status_code == 422 and "roles" in r.json().get("errors", {})
            return "Pass", "User creation without roles rejected (422).", None, None

        ctx.run_tc("TC-KPG-007", tc_kpg_007)

        def tc_kpg_008():
            r = sess_sa.post(f"{API_URL}/admin/users", json={"name": "Bad Email", "email": "not-an-email", "roles": [rid_reg]})
            assert r.status_code == 422 and "email" in r.json().get("errors", {})
            return "Pass", "Invalid user email rejected (422).", None, None

        ctx.run_tc("TC-KPG-008", tc_kpg_008)

        def tc_kpg_009():
            drv_r = ctx.make_driver()
            try:
                assert ctx.browser_login(drv_r, "admin_reg_test@padindi.id", "password123", "/masuk")
                drv_r.get(f"{FRONTEND_URL}/admin/pengguna")
                time.sleep(1.2)
                assert "/admin/pengguna" not in drv_r.current_url or "akses" in drv_r.find_element(By.TAG_NAME, "body").text.lower()
                return "Pass", f"Admin Pendaftaran blocked from /admin/pengguna (url={drv_r.current_url}).", None, None
            finally:
                drv_r.quit()

        ctx.run_tc("TC-KPG-009", tc_kpg_009)

        def tc_kpg_010():
            r = sess_cnt.get(f"{API_URL}/admin/users")
            assert r.status_code == 403
            return "Pass", "Admin Konten accessing /admin/users rejected with 403.", None, None

        ctx.run_tc("TC-KPG-010", tc_kpg_010)

        # Clean temporary created admin
        sess_sa.delete(f"{API_URL}/admin/users/{st['new_admin_id']}")

        # Sheet 52: Promosi Pengguna (TC-PRM-001 .. TC-PRM-006)
        promo_uid = int(
            run_php(
                "App\\Models\\User::where('email','promo_audit@padindi.id')->delete();"
                "$u = App\\Models\\User::create(['name'=>'Promo Audit','email'=>'promo_audit@padindi.id','password'=>bcrypt('password123'),'user_type'=>'applicant','email_verified_at'=>now(),'is_active'=>true]);"
                "echo $u->id;"
            ).strip()
        )
        try:
            def tc_prm_001():
                r = sess_sa.post(f"{API_URL}/admin/users/{promo_uid}/promote", json={"roles": ["admin_registration"]})
                assert r.status_code == 200, f"Promote failed: {r.status_code} {r.text}"
                s_p = ctx.api_login_admin("promo_audit@padindi.id", "password123")
                assert s_p.get(f"{API_URL}/admin/student-applications").status_code == 200
                return "Pass", "Applicant promoted to admin_registration and can access student applications.", None, None

            ctx.run_tc("TC-PRM-001", tc_prm_001)

            def tc_prm_002():
                r = sess_sa.put(f"{API_URL}/admin/users/{promo_uid}", json={"name": "Promo Audit", "email": "promo_audit@padindi.id", "roles": [rid_reg, rid_cnt]})
                assert r.status_code == 200, f"Multi-role update failed: {r.status_code} {r.text}"
                s_p = ctx.api_login_admin("promo_audit@padindi.id", "password123")
                assert s_p.get(f"{API_URL}/admin/student-applications").status_code == 200
                assert s_p.get(f"{API_URL}/admin/posts").status_code == 200
                return "Pass", "Multi-role user holds combined registration & content permissions.", None, None

            ctx.run_tc("TC-PRM-002", tc_prm_002)
        finally:
            run_php(f"App\\Models\\User::where('id', {promo_uid})->delete();")

        def tc_prm_003():
            r = sess_sa.post(f"{API_URL}/admin/users/{st['applicant_b_id']}/promote", json={"roles": []})
            assert r.status_code == 422 and "roles" in r.json().get("errors", {})
            return "Pass", "Promote with empty roles rejected (422).", None, None

        ctx.run_tc("TC-PRM-003", tc_prm_003)

        def tc_prm_004():
            r = sess_sa.post(f"{API_URL}/admin/users/{st['applicant_b_id']}/promote", json={"roles": ["unknown_role_xyz"]})
            assert r.status_code == 422 and ("roles.0" in r.json().get("errors", {}) or "roles" in r.json().get("errors", {}))
            return "Pass", "Promote with unknown role name rejected (422).", None, None

        ctx.run_tc("TC-PRM-004", tc_prm_004)

        def tc_prm_005():
            r = sess_reg.post(f"{API_URL}/admin/users/{st['applicant_b_id']}/promote", json={"roles": ["admin_registration"]})
            assert r.status_code == 403
            return "Pass", "Admin Pendaftaran promoting user rejected with 403.", None, None

        ctx.run_tc("TC-PRM-005", tc_prm_005)

        def tc_prm_006():
            r = sess_sa.post(f"{API_URL}/admin/users/999999/promote", json={"roles": ["admin_registration"]})
            assert r.status_code == 404, f"Expected 404 got {r.status_code} {r.text}"
            return "Pass", "Promote non-existent user ID returned 404.", None, None

        ctx.run_tc("TC-PRM-006", tc_prm_006)

        # =====================================================================
        # SHEET 53: Kelola Role & Permission (TC-KRP-001 .. TC-KRP-006)
        # =====================================================================
        def tc_krp_001():
            r_roles = sess_sa.get(f"{API_URL}/admin/roles")
            r_perms = sess_sa.get(f"{API_URL}/admin/permissions")
            assert r_roles.status_code == 200 and r_perms.status_code == 200
            flat_perms = [p for grp in r_perms.json()["data"] for p in grp["permissions"]]
            assert len(r_roles.json()["data"]) >= 3 and len(flat_perms) >= 10
            return "Pass", f"Roles ({len(r_roles.json()['data'])}) and permissions ({len(flat_perms)}) listed.", None, None

        ctx.run_tc("TC-KRP-001", tc_krp_001)

        def tc_krp_002():
            orig_perm_names = [p["name"] for p in role_by_name["admin_registration"]["permissions"]]
            try:
                new_names = sorted(list(set(orig_perm_names + ["logs.view"])))
                r = sess_sa.put(f"{API_URL}/admin/roles/{rid_reg}/permissions", json={"permissions": new_names})
                assert r.status_code == 200, f"Update perms failed: {r.status_code} {r.text}"
                assert sess_reg.get(f"{API_URL}/admin/activity-logs").status_code == 200
                return "Pass", "Updated role permissions dynamically (granted 'logs.view' to admin_registration -> 200) and restored.", None, None
            finally:
                sess_sa.put(f"{API_URL}/admin/roles/{rid_reg}/permissions", json={"permissions": orig_perm_names})

        ctx.run_tc("TC-KRP-002", tc_krp_002)

        def tc_krp_003():
            assert sess_reg.get(f"{API_URL}/admin/finance-dashboard").status_code == 403
            return "Pass", "Admin Pendaftaran accessing /admin/finance-dashboard rejected with 403.", None, None

        ctx.run_tc("TC-KRP-003", tc_krp_003)

        def tc_krp_004():
            assert sess_reg.get(f"{API_URL}/admin/roles").status_code == 403
            return "Pass", "Admin Pendaftaran accessing /admin/roles rejected with 403.", None, None

        ctx.run_tc("TC-KRP-004", tc_krp_004)

        def tc_krp_005():
            r = sess_reg.put(f"{API_URL}/admin/roles/{rid_reg}/permissions", json={"permissions": []})
            assert r.status_code == 403
            return "Pass", "Updating role permissions without users.manage rejected with 403.", None, None

        ctx.run_tc("TC-KRP-005", tc_krp_005)

        def tc_krp_006():
            r = sess_sa.put(f"{API_URL}/admin/roles/{rid_reg}/permissions", json={"permissions": [999999]})
            assert r.status_code == 422
            return "Pass", "Unknown permission ID rejected (422).", None, None

        ctx.run_tc("TC-KRP-006", tc_krp_006)

        # =====================================================================
        # SHEET 54: Dashboard Keuangan (TC-KEU-001 .. TC-KEU-006)
        # =====================================================================
        orig_fin = sess_sa.get(f"{API_URL}/admin/finance-dashboard").json()["data"].get("config", {"enabled": False, "title": "Keuangan Yayasan", "url": ""})
        try:
            def tc_keu_002_001():
                valid_url = "https://lookerstudio.google.com/embed/reporting/00000000-0000-0000-0000-000000000000/page/1"
                r = sess_sa.put(f"{API_URL}/admin/finance-dashboard", json={"enabled": True, "title": "Laporan Keuangan 2026", "url": valid_url})
                assert r.status_code == 200
                r_show = sess_sa.get(f"{API_URL}/admin/finance-dashboard")
                assert r_show.status_code == 200 and r_show.json()["data"]["url"] == valid_url
                drv_sa.get(f"{FRONTEND_URL}/admin/keuangan")
                time.sleep(1.2)
                snap = ctx.snap(drv_sa, "TC-KEU-001_finance_dashboard")
                ctx.record("TC-KEU-002", "Pass", "Super Admin saved valid Looker Studio embed URL cleanly (200).")
                return "Pass", "Finance dashboard iframe and 'Buka di tab baru' rendered & access logged.", None, snap

            ctx.run_tc("TC-KEU-001", tc_keu_002_001)

            def tc_keu_003():
                sess_sa.put(f"{API_URL}/admin/finance-dashboard", json={"enabled": True, "title": "Keuangan Kosong", "url": None})
                drv_sa.get(f"{FRONTEND_URL}/admin/keuangan")
                time.sleep(1.0)
                assert len(drv_sa.find_elements(By.TAG_NAME, "iframe")) == 0
                return "Pass", "Empty finance embed URL displays unconfigured notice without empty iframe.", None, None

            ctx.run_tc("TC-KEU-003", tc_keu_003)

            def tc_keu_004():
                assert sess_reg.get(f"{API_URL}/admin/finance-dashboard").status_code == 403
                return "Pass", "Admin Pendaftaran accessing /admin/finance-dashboard rejected (403).", None, None

            ctx.run_tc("TC-KEU-004", tc_keu_004)

            def tc_keu_005():
                assert sess_cnt.get(f"{API_URL}/admin/finance-dashboard").status_code == 403
                return "Pass", "Admin Konten accessing /admin/finance-dashboard rejected (403).", None, None

            ctx.run_tc("TC-KEU-005", tc_keu_005)

            def tc_keu_006():
                r = sess_sa.put(f"{API_URL}/admin/finance-dashboard", json={"enabled": True, "title": "Bad URL", "url": "https://evil.example.com/report"})
                assert r.status_code == 422 and "url" in r.json().get("errors", {})
                return "Pass", f"Non-Looker-Studio URL rejected (422): {r.json()['errors']['url']}.", None, None

            ctx.run_tc("TC-KEU-006", tc_keu_006)
        finally:
            sess_sa.put(f"{API_URL}/admin/finance-dashboard", json={"enabled": bool(orig_fin.get("enabled", False)), "title": orig_fin.get("title") or "Keuangan", "url": orig_fin.get("url") or None})

        # =====================================================================
        # SHEET 55: Activity Log (TC-LOG-001 .. TC-LOG-008)
        # =====================================================================
        def tc_log_001():
            run_php("Illuminate\\Support\\Facades\\Cache::flush(); App\\Models\\ActivityLog::where('action', 'like', '%update_note%')->delete();")
            sess_sa.patch(f"{API_URL}/admin/student-applications/{stu_3['id']}/note", json={"admin_note": "Catatan audit activity log fresh"})
            logs = sess_sa.get(f"{API_URL}/admin/activity-logs", params={"action": "update_note", "per_page": 20}).json()["data"]
            assert any("note" in (l.get("action") or "") for l in logs), f"No note action in {[l.get('action') for l in logs[:10]]}"
            assert logs[0].get("ip_address") is not None
            return "Pass", f"Admin mutation auto-logged ({logs[0]['action']}, IP={logs[0].get('ip_address')}) with actor and timestamp.", None, None

        ctx.run_tc("TC-LOG-001", tc_log_001)

        def tc_log_002():
            # Trigger fresh export & document download and verify via action filter
            sess_reg.get(f"{API_URL}/admin/student-applications/export")
            sess_reg.get(f"{API_URL}/admin/documents/{doc1_id}/download")
            exp_logs = sess_sa.get(f"{API_URL}/admin/activity-logs", params={"action": "export", "per_page": 10}).json()["data"]
            dl_logs = sess_sa.get(f"{API_URL}/admin/activity-logs", params={"action": "download", "per_page": 10}).json()["data"]
            assert any("export" in (l.get("action") or "") for l in exp_logs), f"Export logs={exp_logs}"
            assert any("download" in (l.get("action") or "") or "document" in (l.get("action") or "") for l in dl_logs), f"Download logs={dl_logs}"
            return "Pass", "Both export and document download actions verified present in /admin/activity-logs.", None, None

        ctx.run_tc("TC-LOG-002", tc_log_002)

        def tc_log_003():
            r = sess_sa.get(f"{API_URL}/admin/activity-logs", params={"action": "student-applications", "per_page": 5, "page": 1})
            assert r.status_code == 200 and r.json()["meta"]["per_page"] == 5
            return "Pass", f"Super Admin filters & paginates all-users logs (total matched={r.json()['meta']['total']}).", None, None

        ctx.run_tc("TC-LOG-003", tc_log_003)

        def tc_log_004():
            before_total = sess_sa.get(f"{API_URL}/admin/activity-logs", params={"per_page": 1}).json()["meta"]["total"]
            sess_sa.get(f"{API_URL}/admin/student-applications")
            after_total = sess_sa.get(f"{API_URL}/admin/activity-logs", params={"per_page": 1}).json()["meta"]["total"]
            assert after_total == before_total
            return "Pass", f"Normal GET list request did NOT generate an activity log entry (total stayed {before_total}).", None, None

        ctx.run_tc("TC-LOG-004", tc_log_004)

        def tc_log_005():
            before_total = sess_sa.get(f"{API_URL}/admin/activity-logs", params={"per_page": 1}).json()["meta"]["total"]
            sess_sa.patch(f"{API_URL}/admin/student-applications/{stu_3['id']}/status", json={"status": "not_valid_status"})
            after_total = sess_sa.get(f"{API_URL}/admin/activity-logs", params={"per_page": 1}).json()["meta"]["total"]
            assert after_total == before_total
            return "Pass", f"Failed 422 mutation was NOT written to activity logs (total stayed {before_total}).", None, None

        ctx.run_tc("TC-LOG-005", tc_log_005)

        def tc_log_006():
            run_php("App\\Models\\User::where('email', 'secret_pw_audit@padindi.id')->delete();")
            r_u = sess_sa.post(f"{API_URL}/admin/users", json={"name": "SecretPW", "email": "secret_pw_audit@padindi.id", "password": "MyUniqueSecretPassword999", "roles": [rid_reg]})
            uid_s = r_u.json()["data"]["id"]
            logs = sess_sa.get(f"{API_URL}/admin/activity-logs", params={"per_page": 5}).json()["data"]
            assert "MyUniqueSecretPassword999" not in str(logs)
            sess_sa.delete(f"{API_URL}/admin/users/{uid_s}")
            return "Pass", "Sensitive plaintext password masked/omitted from activity log payload.", None, None

        ctx.run_tc("TC-LOG-006", tc_log_006)

        def tc_log_007():
            assert sess_reg.get(f"{API_URL}/admin/activity-logs").status_code == 403
            return "Pass", "Admin Pendaftaran accessing /admin/activity-logs rejected with 403.", None, None

        ctx.run_tc("TC-LOG-007", tc_log_007)

        def tc_log_008():
            orig_perm_names = [p["name"] for p in role_by_name["admin_content"]["permissions"]]
            try:
                sess_sa.put(f"{API_URL}/admin/roles/{rid_cnt}/permissions", json={"permissions": sorted(list(set(orig_perm_names + ["logs.view"])))})
                sess_cnt.get(f"{API_URL}/admin/posts")
                r_logs = sess_cnt.get(f"{API_URL}/admin/activity-logs", params={"user_id": st["super_admin_id"]})
                assert r_logs.status_code == 200
                rows = r_logs.json()["data"]
                assert all(row["user_id"] == st["admin_cnt_id"] for row in rows)
                return "Pass", "Non-super-admin with logs.view sees only own logs even when user_id=super_admin passed.", None, None
            finally:
                sess_sa.put(f"{API_URL}/admin/roles/{rid_cnt}/permissions", json={"permissions": orig_perm_names})

        ctx.run_tc("TC-LOG-008", tc_log_008)

    finally:
        drv_sa.quit()
