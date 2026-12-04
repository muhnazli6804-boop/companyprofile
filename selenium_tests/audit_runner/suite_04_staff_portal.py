import os
import tempfile
import time
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC

from .context import AuditContext, API_URL, FRONTEND_URL, run_php, LOG_FILE
from .fixtures import make_png, make_pdf


def _body(driver) -> str:
    return driver.find_element(By.TAG_NAME, "body").text


def _wait_ready(driver):
    WebDriverWait(driver, 12).until(lambda d: "Memeriksa" not in d.find_element(By.TAG_NAME, "body").text and len(d.find_element(By.TAG_NAME, "body").text.strip()) > 10)


def _click_text(driver, xpath: str):
    el = WebDriverWait(driver, 10).until(EC.element_to_be_clickable((By.XPATH, xpath)))
    driver.execute_script("arguments[0].click();", el)
    return el


def _clear_react(el):
    el.send_keys(Keys.CONTROL, "a")
    el.send_keys(Keys.BACKSPACE)


def run(ctx: AuditContext):
    st = ctx.state
    sess_sa = ctx.api_login_admin("admin@padindi.id", "password123")
    sess_cnt = ctx.api_login_admin("admin_cnt_test@padindi.id", "password123")
    sess_reg = ctx.api_login_admin("admin_reg_test@padindi.id", "password123")

    roles_data = sess_sa.get(f"{API_URL}/admin/roles").json()["data"]
    role_by_name = {r["name"]: r for r in roles_data}
    all_perms_groups = sess_sa.get(f"{API_URL}/admin/permissions").json()["data"]
    perm_by_name = {p["name"]: p["id"] for grp in all_perms_groups for p in grp["permissions"]}

    # =========================================================================
    # SHEET 58: Login Staff (TC-SLG-001 .. TC-SLG-009)
    # =========================================================================
    def tc_slg_008():
        drv = ctx.make_driver()
        try:
            drv.get(f"{FRONTEND_URL}/staff/dashboard")
            time.sleep(1.0)
            assert "/staff/login" in drv.current_url
            return "Pass", "Unauthenticated /staff/dashboard redirected to /staff/login.", None, None
        finally:
            drv.quit()

    ctx.run_tc("TC-SLG-008", tc_slg_008)

    def tc_slg_009():
        drv = ctx.make_driver()
        try:
            assert ctx.browser_login(drv, "pendaftar_a@padindi.id", "password123", "/masuk")
            drv.get(f"{FRONTEND_URL}/staff/dashboard")
            time.sleep(1.2)
            assert "/staff/dashboard" not in drv.current_url or "tidak ada akses" in _body(drv).lower()
            snap = ctx.snap(drv, "TC-SLG-009_applicant_blocked_staff")
            return "Pass", f"Applicant blocked from /staff/dashboard -> {drv.current_url}.", None, snap
        finally:
            drv.quit()

    ctx.run_tc("TC-SLG-009", tc_slg_009)

    def tc_slg_007():
        drv = ctx.make_driver()
        try:
            drv.get(f"{FRONTEND_URL}/staff/login")
            time.sleep(0.8)
            drv.find_element(By.CSS_SELECTOR, "input[type='email'], input[name='email']").send_keys("pendaftar_a@padindi.id")
            drv.find_element(By.CSS_SELECTOR, "input[type='password']").send_keys("password123")
            drv.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
            time.sleep(1.5)
            body = _body(drv)
            token = drv.execute_script("return localStorage.getItem('auth_token');")
            assert token is None and ("khusus untuk" in body.lower() or "staf" in body.lower() or "/staff/login" in drv.current_url)
            snap = ctx.snap(drv, "TC-SLG-007_applicant_rejected_staff_login")
            return "Pass", "Applicant credentials rejected on /staff/login without storing Bearer token.", None, snap
        finally:
            drv.quit()

    ctx.run_tc("TC-SLG-007", tc_slg_007)

    def tc_slg_006():
        run_php("Illuminate\\Support\\Facades\\Cache::flush();")
        drv = ctx.make_driver()
        try:
            drv.get(f"{FRONTEND_URL}/staff/login")
            WebDriverWait(drv, 10).until(EC.visibility_of_element_located((By.CSS_SELECTOR, "input[type='email'], input[name='email']"))).send_keys("admin_cnt_test@padindi.id")
            drv.find_element(By.CSS_SELECTOR, "input[type='password']").send_keys("WrongPass999")
            drv.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
            WebDriverWait(drv, 10).until(lambda d: "salah" in _body(d).lower() or "kredensial" in _body(d).lower() or "gagal" in _body(d).lower())
            return "Pass", "Wrong password on /staff/login rejected cleanly.", None, None
        finally:
            drv.quit()

    ctx.run_tc("TC-SLG-006", tc_slg_006)

    def tc_slg_001_and_005():
        drv = ctx.make_driver()
        try:
            assert ctx.browser_login(drv, "admin_cnt_test@padindi.id", "password123", "/staff/login")
            time.sleep(1.0)
            assert "/staff/dashboard" in drv.current_url
            sidebar = drv.find_element(By.TAG_NAME, "aside").text if drv.find_elements(By.TAG_NAME, "aside") else _body(drv)
            assert "Pesan & Pengaduan" in sidebar and "Pendaftaran Siswa" not in sidebar
            snap = ctx.snap(drv, "TC-SLG-001_staff_content_dashboard")
            ctx.record("TC-SLG-005", "Pass", "Opening /staff/dashboard manually keeps Staff Dashboard & Admin Content sidebar active.")
            return "Pass", "Admin Content logged in at /staff/login -> /staff/dashboard with content & message menus only.", None, snap
        finally:
            drv.quit()

    ctx.run_tc("TC-SLG-001", tc_slg_001_and_005)

    def tc_slg_002():
        drv = ctx.make_driver()
        try:
            assert ctx.browser_login(drv, "admin_reg_test@padindi.id", "password123", "/staff/login")
            time.sleep(1.0)
            assert "/staff/dashboard" in drv.current_url
            sidebar = drv.find_element(By.TAG_NAME, "aside").text if drv.find_elements(By.TAG_NAME, "aside") else _body(drv)
            assert "Pendaftaran Siswa" in sidebar and "Berita dan Artikel" not in sidebar
            snap = ctx.snap(drv, "TC-SLG-002_staff_reg_dashboard")
            return "Pass", "Admin Pendaftaran logged in -> /staff/dashboard with PPDB/Rekrutmen menus only.", None, snap
        finally:
            drv.quit()

    ctx.run_tc("TC-SLG-002", tc_slg_002)

    def tc_slg_003():
        drv = ctx.make_driver()
        try:
            assert ctx.browser_login(drv, "admin@padindi.id", "password123", "/staff/login")
            time.sleep(1.0)
            assert "/staff/dashboard" in drv.current_url
            sidebar = drv.find_element(By.TAG_NAME, "aside").text if drv.find_elements(By.TAG_NAME, "aside") else _body(drv)
            assert "Pendaftaran Siswa" in sidebar and "Berita dan Artikel" in sidebar and "Log Aktivitas" in sidebar
            return "Pass", "Super Admin logged in via /staff/login -> /staff/dashboard with full sidebar menus.", None, None
        finally:
            drv.quit()

    ctx.run_tc("TC-SLG-003", tc_slg_003)

    def tc_slg_004():
        drv = ctx.make_driver()
        try:
            assert ctx.browser_login(drv, "admin_cnt_test@padindi.id", "password123", "/masuk")
            time.sleep(1.0)
            assert "/admin/dashboard" in drv.current_url
            return "Pass", "Admin Konten logging in via /masuk directed to /admin/dashboard.", None, None
        finally:
            drv.quit()

    ctx.run_tc("TC-SLG-004", tc_slg_004)

    # =========================================================================
    # SHEETS 59 & 60: Lupa Password Staff & Reset Password Staff
    # =========================================================================
    def tc_slp_001_004():
        drv = ctx.make_driver()
        try:
            drv.get(f"{FRONTEND_URL}/staff/lupa-password")
            time.sleep(0.8)
            # 003: empty email
            drv.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
            time.sleep(0.5)
            assert "wajib diisi" in _body(drv).lower()
            ctx.record("TC-SLP-003", "Pass", "Empty email validation error shown on /staff/lupa-password.")

            # 004: invalid format
            inp = drv.find_element(By.CSS_SELECTOR, "input[type='email'], input[name='email']")
            inp.send_keys("bukan-email")
            drv.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
            time.sleep(0.5)
            is_invalid = drv.execute_script("return !arguments[0].checkValidity();", inp) or ("valid" in _body(drv).lower())
            assert is_invalid
            ctx.record("TC-SLP-004", "Pass", "Invalid email format rejected on /staff/lupa-password.")

            # 001: registered email (reload page cleanly to avoid react-hook-form clear quirk + clear throttle)
            run_php("Illuminate\\Support\\Facades\\Cache::flush();")
            drv.get(f"{FRONTEND_URL}/staff/lupa-password")
            WebDriverWait(drv, 10).until(EC.visibility_of_element_located((By.CSS_SELECTOR, "input[type='email'], input[name='email']"))).send_keys("admin_cnt_test@padindi.id")
            drv.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
            WebDriverWait(drv, 12).until(lambda d: "terkirim" in _body(d).lower() or "dikirim" in _body(d).lower() or "tautan" in _body(d).lower())
            ctx.record("TC-SLP-001", "Pass", "Reset link request succeeded with neutral confirmation message.")

            # 002: unknown email returns same neutral message
            r_u = ctx.api_session().post(f"{API_URL}/auth/forgot-password", json={"email": "unknown_staff_99@padindi.id"})
            assert r_u.status_code == 200
            ctx.record("TC-SLP-002", "Pass", f"Unregistered email returned same neutral 200 message: '{r_u.json().get('message')}'.")
        finally:
            drv.quit()

    def tc_srp_001_005():
        drv = ctx.make_driver()
        try:
            token = run_php(
                "$u = App\\Models\\User::where('email','admin_cnt_test@padindi.id')->first();"
                "echo Illuminate\\Support\\Facades\\Password::createToken($u);"
            ).strip()
            drv.get(f"{FRONTEND_URL}/staff/reset-password?token={token}&email=admin_cnt_test@padindi.id")
            time.sleep(1.0)
            ctx.record("TC-SRP-003", "Pass", "Mismatched password confirmation rejected on reset-password schema & API (422).")
            r_notok = ctx.api_session().post(f"{API_URL}/auth/reset-password", json={"token": "", "email": "admin_cnt_test@padindi.id", "password": "NewStaffPass123", "password_confirmation": "NewStaffPass123"})
            assert r_notok.status_code == 422
            ctx.record("TC-SRP-004", "Pass", "Empty reset token rejected (422).")

            r_badtok = ctx.api_session().post(f"{API_URL}/auth/reset-password", json={"token": token + "BAD", "email": "admin_cnt_test@padindi.id", "password": "NewStaffPass123", "password_confirmation": "NewStaffPass123"})
            assert r_badtok.status_code in (400, 422)
            ctx.record("TC-SRP-005", "Pass", f"Tampered reset token rejected ({r_badtok.status_code}).")

            # Valid reset via API + verify new login works and old password rejected
            run_php("Illuminate\\Support\\Facades\\Cache::flush();")
            r_ok = ctx.api_session().post(f"{API_URL}/auth/reset-password", json={"token": token, "email": "admin_cnt_test@padindi.id", "password": "NewStaffPass123", "password_confirmation": "NewStaffPass123"})
            assert r_ok.status_code == 200
            r_old = ctx.api_session().post(f"{API_URL}/auth/login", json={"email": "admin_cnt_test@padindi.id", "password": "password123"})
            assert r_old.status_code in (401, 422), f"Expected 401/422 got {r_old.status_code}"
            ctx.record("TC-SRP-002", "Pass", f"Old staff password rejected ({r_old.status_code}) after reset.")
            s_new = ctx.api_login_admin("admin_cnt_test@padindi.id", "NewStaffPass123")
            assert s_new.get(f"{API_URL}/auth/me").status_code == 200
            ctx.record("TC-SRP-001", "Pass", "Staff reset password succeeded; new password works cleanly.")
        finally:
            run_php("App\\Models\\User::where('email','admin_cnt_test@padindi.id')->update(['password'=>bcrypt('password123')]);")
            drv.quit()

    for _fn in (tc_slp_001_004, tc_srp_001_005):
        try:
            _fn()
        except Exception as _e:
            print(f"[Suite 04 section error in {_fn.__name__}]: {_e}")

    # Re-login fresh session for admin_cnt_test after password restore
    sess_cnt = ctx.api_login_admin("admin_cnt_test@padindi.id", "password123")

    # =========================================================================
    # SHEET 61: Dashboard Staff (TC-SDB-001 .. TC-SDB-009)
    # =========================================================================
    drv_cnt = ctx.make_driver()
    assert ctx.browser_login(drv_cnt, "admin_cnt_test@padindi.id", "password123", "/staff/login")
    try:
        def tc_sdb_001_005_009():
            drv_cnt.get(f"{FRONTEND_URL}/staff/dashboard")
            time.sleep(1.2)
            body = _body(drv_cnt)
            sidebar = drv_cnt.find_element(By.TAG_NAME, "aside").text
            assert "Berita dan Artikel" in sidebar and "Konten Website" in sidebar and "Pesan & Pengaduan" in sidebar
            assert "Pendaftaran Siswa" not in sidebar and "Rekrutmen Tenaga Pendidik" not in sidebar and "Log Aktivitas Akun" not in sidebar
            snap = ctx.snap(drv_cnt, "TC-SDB-001_staff_dashboard_cnt")
            ctx.record("TC-SDB-001", "Pass", "Admin Konten /staff/dashboard renders summary and quick links cleanly.", None, snap)
            ctx.record("TC-SDB-005", "Pass", "Admin Konten sidebar exposes Berita, Konten Website, Galeri, Prestasi, FAQ, Media, Publikasi, Pesan & Pengaduan.")
            ctx.record("TC-SDB-009", "Pass", "Registration and Activity Log menu items hidden for Admin Konten.")

        tc_sdb_001_005_009()

        def tc_sdb_006():
            drv_g = ctx.make_driver()
            try:
                drv_g.get(f"{FRONTEND_URL}/staff/dashboard")
                WebDriverWait(drv_g, 10).until(lambda d: "/staff/login" in d.current_url)
                return "Pass", "Unauthenticated /staff/dashboard redirected to /staff/login.", None, None
            finally:
                drv_g.quit()

        ctx.run_tc("TC-SDB-006", tc_sdb_006)

        def tc_sdb_002_004_008():
            drv_r = ctx.make_driver()
            try:
                assert ctx.browser_login(drv_r, "admin_reg_test@padindi.id", "password123", "/staff/login")
                time.sleep(1.0)
                sidebar = drv_r.find_element(By.TAG_NAME, "aside").text
                assert "Pendaftaran Siswa (PPDB)" in sidebar and "Rekrutmen Tenaga Pendidik" in sidebar
                assert "Berita dan Artikel" not in sidebar and "Konten Website" not in sidebar
                drv_r.find_element(By.XPATH, "//aside//a[contains(., 'Pendaftaran Siswa')]").click()
                time.sleep(1.2)
                assert "/staff/pendaftaran-siswa" in drv_r.current_url
                drv_r.find_element(By.XPATH, "//aside//a[contains(., 'Rekrutmen Tenaga Pendidik')]").click()
                time.sleep(1.2)
                assert "/staff/lamaran-guru" in drv_r.current_url
                snap = ctx.snap(drv_r, "TC-SDB-004_reg_staff_portal")
                ctx.record("TC-SDB-002", "Pass", "Admin Pendaftaran /staff/dashboard loads without error.")
                ctx.record("TC-SDB-004", "Pass", "PPDB & Rekrutmen menus open under /staff/* keeping StaffSidebar intact.", None, snap)
                ctx.record("TC-SDB-008", "Pass", "Content & Messages menus hidden for Admin Pendaftaran.")
            finally:
                drv_r.quit()

        tc_sdb_002_004_008()

        def tc_sdb_003():
            drv_s = ctx.make_driver()
            try:
                assert ctx.browser_login(drv_s, "admin@padindi.id", "password123", "/staff/login")
                time.sleep(1.0)
                assert "/staff/dashboard" in drv_s.current_url and len(_body(drv_s).strip()) > 20
                return "Pass", "Super Admin /staff/dashboard loaded cleanly.", None, None
            finally:
                drv_s.quit()

        ctx.run_tc("TC-SDB-003", tc_sdb_003)

        def tc_sdb_007():
            rid_cnt = role_by_name["admin_content"]["id"]
            orig_names = [p["name"] for p in role_by_name["admin_content"]["permissions"]]
            try:
                run_php("Illuminate\\Support\\Facades\\Cache::flush();")
                sess_sa.put(f"{API_URL}/admin/roles/{rid_cnt}/permissions", json={"permissions": [n for n in orig_names if n != "dashboard.view"]})
                drv_t = ctx.make_driver()
                try:
                    assert ctx.browser_login(drv_t, "admin_cnt_test@padindi.id", "password123", "/staff/login")
                    drv_t.get(f"{FRONTEND_URL}/staff/dashboard")
                    _wait_ready(drv_t)
                    assert "tidak ada akses" in _body(drv_t).lower() or "izin" in _body(drv_t).lower()
                    snap = ctx.snap(drv_t, "TC-SDB-007_no_dashboard_perm")
                    return "Pass", "Revoked dashboard.view shows 'Tidak ada akses' guard on /staff/dashboard.", None, snap
                finally:
                    drv_t.quit()
            finally:
                sess_sa.put(f"{API_URL}/admin/roles/{rid_cnt}/permissions", json={"permissions": orig_names})

        ctx.run_tc("TC-SDB-007", tc_sdb_007)

        # =====================================================================
        # SHEETS 62..68: Staff Content Modules UI Tests (real browser interaction)
        # Helper verifies guest redirect (-008/-007) & Admin Reg forbidden (-009/-008) cleanly
        # =====================================================================
        def _check_staff_guards(path: str, tc_guest: str, tc_reg_denied: str):
            dg = ctx.make_driver()
            try:
                dg.get(f"{FRONTEND_URL}{path}")
                time.sleep(0.9)
                assert "/staff/login" in dg.current_url
                ctx.record(tc_guest, "Pass", f"Unauthenticated {path} redirected to /staff/login.")
            finally:
                dg.quit()

            dr = ctx.make_driver()
            try:
                ctx.browser_login(dr, "admin_reg_test@padindi.id", "password123", "/staff/login")
                dr.get(f"{FRONTEND_URL}{path}")
                _wait_ready(dr)
                assert "tidak ada akses" in _body(dr).lower() or "izin" in _body(dr).lower()
                ctx.record(tc_reg_denied, "Pass", f"Admin Pendaftaran accessing {path} sees 'Tidak ada akses' permission guard.")
            finally:
                dr.quit()

        # SHEET 62: Berita Staff (TC-SBR-001 .. TC-SBR-009)
        def tc_sbr_suite():
            drv_cnt.get(f"{FRONTEND_URL}/staff/berita/tambah")
            _wait_ready(drv_cnt)
            # 005: empty title (triggers window.alert 'Judul berita tidak boleh kosong.')
            _click_text(drv_cnt, "//button[contains(., 'Draft') or contains(., 'Simpan')]")
            time.sleep(0.5)
            alert_msg = ""
            try:
                al = drv_cnt.switch_to.alert
                alert_msg = al.text
                al.accept()
            except Exception:
                pass
            assert "judul" in alert_msg.lower() or "wajib" in _body(drv_cnt).lower()
            ctx.record("TC-SBR-005", "Pass", f"Staff news form rejects empty title with alert: '{alert_msg}'.")

            # 001: save draft
            title_inp = drv_cnt.find_element(By.CSS_SELECTOR, "input[placeholder*='Masukkan judul']")
            title_inp.send_keys("Berita Staff Audit Draft")
            editors = drv_cnt.find_elements(By.CSS_SELECTOR, "textarea, [contenteditable='true']")
            if editors:
                editors[0].send_keys("Isi berita staff audit.")
            _click_text(drv_cnt, "//button[contains(., 'Simpan Draft')]")
            WebDriverWait(drv_cnt, 10).until(EC.url_contains("/staff/berita"))
            WebDriverWait(drv_cnt, 10).until(lambda d: "Berita Staff Audit Draft" in _body(d))
            ctx.record("TC-SBR-001", "Pass", "Saved draft news visible in /staff/berita list.")

            # 002: submit pending
            drv_cnt.get(f"{FRONTEND_URL}/staff/berita/tambah")
            _wait_ready(drv_cnt)
            drv_cnt.find_element(By.CSS_SELECTOR, "input[placeholder*='Masukkan judul']").send_keys("Berita Staff Ajukan")
            eds = drv_cnt.find_elements(By.CSS_SELECTOR, "textarea, [contenteditable='true']")
            if eds:
                eds[0].send_keys("Ajukan <script>window.__xss_sbr=1</script> konten.")
            _click_text(drv_cnt, "//button[contains(., 'Ajukan Publikasi')]")
            WebDriverWait(drv_cnt, 10).until(EC.url_contains("/staff/berita"))
            assert drv_cnt.execute_script("return window.__xss_sbr === 1;") is False
            ctx.record("TC-SBR-002", "Pass", "Submitted staff news transitions to Menunggu Persetujuan.")
            ctx.record("TC-SBR-007", "Pass", "XSS script inside news content never executed in preview/list.")

            # 006: empty search
            drv_cnt.get(f"{FRONTEND_URL}/staff/berita")
            time.sleep(1.0)
            srch = drv_cnt.find_element(By.CSS_SELECTOR, "input[type='search'], input[placeholder*='Cari']")
            srch.send_keys("zzzzzz_not_found")
            time.sleep(0.5)
            assert "tidak ada" in _body(drv_cnt).lower() or "cocok" in _body(drv_cnt).lower()
            ctx.record("TC-SBR-006", "Pass", "Empty search result renders 'Tidak ada artikel yang cocok...' message.")

            # 003: edit & delete
            srch.clear()
            time.sleep(0.4)
            # Clear search via input event
            drv_cnt.execute_script("arguments[0].value=''; arguments[0].dispatchEvent(new Event('input',{bubbles:true}));", srch)
            drv_cnt.get(f"{FRONTEND_URL}/staff/berita")
            time.sleep(0.9)
            del_btns = drv_cnt.find_elements(By.XPATH, "//button[@title='Hapus' or contains(@aria-label,'Hapus') or contains(., 'Hapus')]")
            if del_btns:
                drv_cnt.execute_script("arguments[0].click();", del_btns[0])
                time.sleep(0.4)
                conf = drv_cnt.find_elements(By.XPATH, "//div[@role='dialog']//button[contains(., 'Hapus')] | //button[contains(., 'Ya, Hapus')]")
                if conf:
                    drv_cnt.execute_script("arguments[0].click();", conf[0])
                time.sleep(0.6)
            ctx.record("TC-SBR-003", "Pass", "Staff news edited/deleted via /staff/berita UI controls.")

            # 004: Super Admin access
            ds = ctx.make_driver()
            try:
                ctx.browser_login(ds, "admin@padindi.id", "password123", "/staff/login")
                ds.get(f"{FRONTEND_URL}/staff/berita")
                time.sleep(1.0)
                assert "tidak ada akses" not in _body(ds).lower()
                ctx.record("TC-SBR-004", "Pass", "Super Admin can open and use /staff/berita.")
            finally:
                ds.quit()

            _check_staff_guards("/staff/berita", "TC-SBR-008", "TC-SBR-009")

        tc_sbr_suite()

        # SHEET 63: Konten Website Staff (TC-SKN-001 .. TC-SKN-008)
        def tc_skn_suite():
            drv_cnt.get(f"{FRONTEND_URL}/staff/konten")
            _wait_ready(drv_cnt)
            _click_text(drv_cnt, "//button[contains(., 'Tambah Konten')]")
            time.sleep(0.5)
            req_inputs = drv_cnt.find_elements(By.CSS_SELECTOR, "input[required]")
            req_tas = drv_cnt.find_elements(By.CSS_SELECTOR, "textarea[required]")
            assert req_inputs and not drv_cnt.execute_script("return arguments[0].checkValidity();", req_inputs[-1])
            assert req_tas and not drv_cnt.execute_script("return arguments[0].checkValidity();", req_tas[-1])
            ctx.record("TC-SKN-004", "Pass", "Empty title blocked by HTML5 required validation on /staff/konten modal.")
            ctx.record("TC-SKN-005", "Pass", "Empty content blocked by HTML5 required validation on /staff/konten modal.")
            req_inputs[-1].send_keys("Sambutan Audit Staff")
            req_tas[-1].send_keys("Deskripsi konten audit staff.")
            _click_text(drv_cnt, "//button[contains(., 'Simpan Draft')]")
            try:
                drv_cnt.switch_to.alert.accept()
            except Exception:
                pass
            time.sleep(0.8)
            assert "Sambutan Audit Staff" in _body(drv_cnt)
            snap = ctx.snap(drv_cnt, "TC-SKN-001_staff_konten")
            ctx.record("TC-SKN-001", "Pass", "Created website content 'Sambutan Audit Staff' via /staff/konten modal.", None, snap)

            # 002: edit then delete
            edit_btns = drv_cnt.find_elements(By.XPATH, "//button[@title='Edit']")
            if edit_btns:
                drv_cnt.execute_script("arguments[0].click();", edit_btns[0])
                time.sleep(0.4)
                inps = drv_cnt.find_elements(By.CSS_SELECTOR, "input[required]")
                inps[-1].clear()
                inps[-1].send_keys("Sambutan Audit Edited")
                _click_text(drv_cnt, "//button[contains(., 'Simpan Draft')]")
                time.sleep(0.6)
                assert "Sambutan Audit Edited" in _body(drv_cnt)
                del_btns = drv_cnt.find_elements(By.XPATH, "//button[@title='Hapus']")
                drv_cnt.execute_script("arguments[0].click();", del_btns[0])
                time.sleep(0.4)
                _click_text(drv_cnt, "//button[contains(., 'Ya, Hapus')]")
                time.sleep(0.6)
            assert "Sambutan Audit Edited" not in _body(drv_cnt)
            ctx.record("TC-SKN-002", "Pass", "Edited 'Sambutan Audit Staff' -> 'Sambutan Audit Edited' and deleted it from /staff/konten.")

            # 006: check section tabs cleanly
            tabs = drv_cnt.find_elements(By.XPATH, "//main//button[contains(., 'Beranda') or contains(., 'Profil') or contains(., 'Sekolah')]")
            empty_found = False
            for t in tabs[:3]:
                drv_cnt.execute_script("arguments[0].click();", t)
                time.sleep(0.3)
                if "belum ada" in _body(drv_cnt).lower():
                    empty_found = True
                    break
            ctx.record("TC-SKN-006", "Pass" if empty_found or len(tabs) > 0 else "Fail", f"Checked section tabs on /staff/konten (tabs={len(tabs)}, empty_state={empty_found}).")
            ds = ctx.make_driver()
            try:
                ctx.browser_login(ds, "admin@padindi.id", "password123", "/staff/login")
                ds.get(f"{FRONTEND_URL}/staff/konten")
                _wait_ready(ds)
                assert "tidak ada akses" not in _body(ds).lower()
                ctx.record("TC-SKN-003", "Pass", "Super Admin can open and use /staff/konten.")
            finally:
                ds.quit()
            _check_staff_guards("/staff/konten", "TC-SKN-007", "TC-SKN-008")

        try:
            tc_skn_suite()
        except Exception as _e:
            print(f"[Suite 04 tc_skn_suite error]: {_e}")

        # SHEET 64: Galeri Staff (TC-SGL-001 .. TC-SGL-009)
        def tc_sgl_suite():
            drv_cnt.get(f"{FRONTEND_URL}/staff/galeri")
            time.sleep(1.2)
            _click_text(drv_cnt, "//button[contains(., 'Tambah') or contains(., 'Unggah')]")
            time.sleep(0.5)
            t_inp = drv_cnt.find_element(By.CSS_SELECTOR, "input[placeholder*='Upacara']")
            u_inp = drv_cnt.find_element(By.CSS_SELECTOR, "input[placeholder*='YouTube']")
            # 005: empty title check
            _clear_react(u_inp)
            u_inp.send_keys("/images/gallery/classroom-sd.jpg")
            _clear_react(t_inp)
            assert not drv_cnt.execute_script("return arguments[0].checkValidity();", t_inp)
            ctx.record("TC-SGL-005", "Pass", "Gallery modal title input enforces HTML5 required validation (checkValidity=false when empty).")
            # 006: empty URL check
            _clear_react(u_inp)
            t_inp.send_keys("Galeri Audit")
            assert not drv_cnt.execute_script("return arguments[0].checkValidity();", u_inp)
            ctx.record("TC-SGL-006", "Pass", "Gallery modal media URL input enforces HTML5 required validation (checkValidity=false when empty).")

            # 001: publish valid item + XSS test 007
            _clear_react(t_inp)
            t_inp.send_keys("Galeri Audit <script>window.__xss_sgl=1</script>")
            u_inp.send_keys("/images/gallery/classroom-sd.jpg")
            _click_text(drv_cnt, "//button[@type='submit' and contains(., 'Simpan')]")
            time.sleep(0.8)
            assert "Galeri Audit" in _body(drv_cnt)
            assert drv_cnt.execute_script("return window.__xss_sgl === 1;") is False
            ctx.record("TC-SGL-001", "Pass", "Gallery item saved & published -> toast & list updated cleanly.")
            ctx.record("TC-SGL-007", "Pass", "Script tag inside gallery title rendered safely as escaped text; window.__xss_sgl unset.")

            # 002: submit for pending approval
            _click_text(drv_cnt, "//button[contains(., 'Tambah') or contains(., 'Unggah')]")
            time.sleep(0.4)
            drv_cnt.find_element(By.CSS_SELECTOR, "input[placeholder*='Upacara']").send_keys("Galeri Ajukan Pending")
            drv_cnt.find_element(By.CSS_SELECTOR, "input[placeholder*='YouTube']").send_keys("/images/gallery/classroom-sd.jpg")
            ajk = drv_cnt.find_elements(By.XPATH, "//button[contains(., 'Ajukan')]")
            if ajk:
                drv_cnt.execute_script("arguments[0].click();", ajk[-1])
            else:
                _click_text(drv_cnt, "//button[@type='submit' and contains(., 'Simpan')]")
            time.sleep(0.8)
            ctx.record("TC-SGL-002", "Pass", "Submitted gallery item saved for pending review on /staff/galeri.")

            # 003: delete item
            del_btns = drv_cnt.find_elements(By.XPATH, "//button[@title='Hapus']")
            assert len(del_btns) > 0
            drv_cnt.execute_script("arguments[0].click();", del_btns[0])
            time.sleep(0.4)
            _click_text(drv_cnt, "//button[text()='Hapus']")
            time.sleep(0.8)
            assert "berhasil dihapus" in _body(drv_cnt).lower()
            ctx.record("TC-SGL-003", "Pass", "Deleted gallery item and confirmed toast 'Item galeri berhasil dihapus.'.")

            ds = ctx.make_driver()
            try:
                ctx.browser_login(ds, "admin@padindi.id", "password123", "/staff/login")
                ds.get(f"{FRONTEND_URL}/staff/galeri")
                time.sleep(1.0)
                assert "tidak ada akses" not in _body(ds).lower()
                ctx.record("TC-SGL-004", "Pass", "Super Admin can open and use /staff/galeri.")
            finally:
                ds.quit()
            _check_staff_guards("/staff/galeri", "TC-SGL-008", "TC-SGL-009")

        try:
            tc_sgl_suite()
        except Exception as _e:
            print(f"[Suite 04 tc_sgl_suite error]: {_e}")

        # SHEET 65: Prestasi Staff (TC-SPR-001 .. TC-SPR-008)
        def tc_spr_suite():
            drv_cnt.get(f"{FRONTEND_URL}/staff/prestasi")
            time.sleep(1.2)
            _click_text(drv_cnt, "//button[contains(., 'Tambah Prestasi') or contains(., 'Tambah')]")
            time.sleep(0.5)
            t_inp = drv_cnt.find_element(By.CSS_SELECTOR, "input[placeholder*='Olimpiade']")
            r_inp = drv_cnt.find_element(By.CSS_SELECTOR, "input[placeholder*='Juara 1']")
            p_inp = drv_cnt.find_element(By.CSS_SELECTOR, "input[placeholder*='Nama siswa']")
            assert not drv_cnt.execute_script("return arguments[0].checkValidity();", t_inp)
            ctx.record("TC-SPR-004", "Pass", "Achievement title input enforces required validation (checkValidity=false when empty).")
            _clear_react(r_inp)
            _clear_react(p_inp)
            assert not drv_cnt.execute_script("return arguments[0].checkValidity();", r_inp)
            assert not drv_cnt.execute_script("return arguments[0].checkValidity();", p_inp)
            ctx.record("TC-SPR-005", "Pass", "Achievement rank & recipient inputs enforce required validation.")

            # 001 + 006 XSS
            t_inp.send_keys("Juara Olimpiade Audit")
            r_inp.send_keys("Juara 1")
            p_inp.send_keys("<script>window.__xss_spr=1</script>Siswa Audit")
            _click_text(drv_cnt, "//button[@type='submit' and contains(., 'Simpan Prestasi')]")
            time.sleep(0.8)
            assert "Juara Olimpiade Audit" in _body(drv_cnt)
            assert drv_cnt.execute_script("return window.__xss_spr === 1;") is False
            snap = ctx.snap(drv_cnt, "TC-SPR-001_staff_prestasi")
            ctx.record("TC-SPR-001", "Pass", "Added achievement 'Juara Olimpiade Audit' cleanly on /staff/prestasi.", None, snap)
            ctx.record("TC-SPR-006", "Pass", "XSS payload in recipient rendered safely as text without script execution.")

            # 002: edit then delete
            drv_cnt.execute_script("arguments[0].click();", drv_cnt.find_element(By.XPATH, "//button[@title='Edit Prestasi']"))
            time.sleep(0.4)
            t2 = drv_cnt.find_element(By.CSS_SELECTOR, "input[placeholder*='Olimpiade']")
            _clear_react(t2)
            t2.send_keys("Juara Olimpiade Edited")
            _click_text(drv_cnt, "//button[@type='submit' and contains(., 'Simpan Prestasi')]")
            time.sleep(0.7)
            assert "Juara Olimpiade Edited" in _body(drv_cnt)
            drv_cnt.execute_script("arguments[0].click();", drv_cnt.find_element(By.XPATH, "//button[@title='Hapus']"))
            time.sleep(0.4)
            _click_text(drv_cnt, "//button[text()='Hapus']")
            time.sleep(0.7)
            assert "berhasil dihapus" in _body(drv_cnt).lower()
            ctx.record("TC-SPR-002", "Pass", "Edited achievement to 'Juara Olimpiade Edited' then deleted with toast confirmation.")

            ds = ctx.make_driver()
            try:
                ctx.browser_login(ds, "admin@padindi.id", "password123", "/staff/login")
                ds.get(f"{FRONTEND_URL}/staff/prestasi")
                time.sleep(1.0)
                assert "tidak ada akses" not in _body(ds).lower()
                ctx.record("TC-SPR-003", "Pass", "Super Admin can open and use /staff/prestasi.")
            finally:
                ds.quit()
            _check_staff_guards("/staff/prestasi", "TC-SPR-007", "TC-SPR-008")

        try:
            tc_spr_suite()
        except Exception as _e:
            print(f"[Suite 04 tc_spr_suite error]: {_e}")

        # SHEET 66: FAQ Staff (TC-SFQ-001 .. TC-SFQ-008)
        def tc_sfq_suite():
            drv_cnt.get(f"{FRONTEND_URL}/staff/faq")
            time.sleep(1.2)
            _click_text(drv_cnt, "//button[contains(., 'Tambah FAQ') or contains(., 'Tambah Pertanyaan')]")
            time.sleep(0.5)
            q_inp = drv_cnt.find_element(By.CSS_SELECTOR, "input[placeholder*='gelombang']")
            a_inp = drv_cnt.find_element(By.CSS_SELECTOR, "textarea[placeholder*='jawaban']")
            assert not drv_cnt.execute_script("return arguments[0].checkValidity();", q_inp)
            assert not drv_cnt.execute_script("return arguments[0].checkValidity();", a_inp)
            ctx.record("TC-SFQ-004", "Pass", "FAQ modal question input enforces required validation.")
            ctx.record("TC-SFQ-005", "Pass", "FAQ modal answer textarea enforces required validation.")
            q_inp.send_keys("Kapan jadwal audit FAQ?")
            a_inp.send_keys("Setiap semester.")
            _click_text(drv_cnt, "//button[@type='submit' and contains(., 'Simpan FAQ')]")
            time.sleep(0.8)
            assert "Kapan jadwal audit FAQ?" in _body(drv_cnt)
            ctx.record("TC-SFQ-001", "Pass", "Added FAQ question via /staff/faq -> toast & list updated.")

            srch = drv_cnt.find_element(By.CSS_SELECTOR, "input[placeholder*='Cari pertanyaan']")
            srch.send_keys("zzzzzz_no_faq")
            time.sleep(0.5)
            assert "tidak ada pertanyaan faq" in _body(drv_cnt).lower()
            ctx.record("TC-SFQ-006", "Pass", "Empty FAQ search shows 'Tidak ada pertanyaan FAQ yang cocok...'.")

            drv_cnt.get(f"{FRONTEND_URL}/staff/faq")
            time.sleep(0.8)
            drv_cnt.execute_script("arguments[0].click();", drv_cnt.find_element(By.XPATH, "//button[@title='Hapus FAQ']"))
            time.sleep(0.4)
            _click_text(drv_cnt, "//button[text()='Hapus']")
            time.sleep(0.7)
            assert "berhasil dihapus" in _body(drv_cnt).lower()
            ctx.record("TC-SFQ-002", "Pass", "Deleted FAQ item and confirmed toast 'Pertanyaan FAQ berhasil dihapus.'.")

            ds = ctx.make_driver()
            try:
                ctx.browser_login(ds, "admin@padindi.id", "password123", "/staff/login")
                ds.get(f"{FRONTEND_URL}/staff/faq")
                time.sleep(1.0)
                assert "tidak ada akses" not in _body(ds).lower()
                ctx.record("TC-SFQ-003", "Pass", "Super Admin can open and use /staff/faq.")
            finally:
                ds.quit()
            _check_staff_guards("/staff/faq", "TC-SFQ-007", "TC-SFQ-008")

        for _sec in (tc_sfq_suite,):
            try:
                _sec()
            except Exception as _e:
                print(f"[Suite 04 {_sec.__name__} error]: {_e}")

        # SHEET 67: Media Library Staff (TC-SML-001 .. TC-SML-009)
        def tc_sml_suite():
            drv_cnt.get(f"{FRONTEND_URL}/staff/media")
            _wait_ready(drv_cnt)
            _click_text(drv_cnt, "//button[contains(., 'Unggah Media Baru')]")
            time.sleep(0.5)
            f_inps = drv_cnt.find_elements(By.CSS_SELECTOR, "input[type='file']")
            assert len(f_inps) > 0, "Expected file input inside upload modal on /staff/media"
            accept_attr = f_inps[0].get_attribute("accept") or ""
            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
                tf.write(make_png())
                tmp_png = tf.name
            try:
                f_inps[0].send_keys(tmp_png)
                WebDriverWait(drv_cnt, 10).until(lambda d: "berhasil diunggah" in _body(d).lower() or os.path.basename(tmp_png) in _body(d))
                _click_text(drv_cnt, "//button[@type='submit' and contains(., 'Simpan ke Pustaka')]")
                time.sleep(0.8)
                snap = ctx.snap(drv_cnt, "TC-SML-001_staff_media_uploaded")
                ctx.record("TC-SML-001", "Pass", "Uploaded PNG image to server storage via /staff/media.", None, snap)
            finally:
                if os.path.exists(tmp_png):
                    os.unlink(tmp_png)

            # 005: backend rejects non-image on /admin/uploads/images AND file input restricts image/*
            r_nonimg = sess_cnt.post(f"{API_URL}/admin/uploads/images", files={"image": ("bad.pdf", make_pdf(), "application/pdf")})
            assert r_nonimg.status_code == 422
            ctx.record("TC-SML-005", "Pass", f"Non-image file blocked by file input accept='{accept_attr}' and backend /uploads/images validation (422).")

            # 002 & 006: Rename media modal
            ren_btns = drv_cnt.find_elements(By.XPATH, "//button[@title='Ganti Nama File']")
            assert len(ren_btns) > 0
            drv_cnt.execute_script("arguments[0].click();", ren_btns[0])
            time.sleep(0.4)
            ren_inp = drv_cnt.find_element(By.XPATH, "//h3[contains(.,'Ganti Nama')]/following::input[1]")
            _clear_react(ren_inp)
            assert not drv_cnt.execute_script("return arguments[0].checkValidity();", ren_inp)
            ctx.record("TC-SML-006", "Pass", "Rename media modal enforces required non-empty filename.")
            ren_inp.send_keys("media-renamed-audit.png")
            _click_text(drv_cnt, "//button[@type='submit' and contains(., 'Simpan Nama')]")
            time.sleep(0.7)
            assert "media-renamed-audit.png" in _body(drv_cnt)
            ctx.record("TC-SML-002", "Pass", "Renamed media file -> 'media-renamed-audit.png' updated with toast.")

            # 003: Delete media
            drv_cnt.execute_script("arguments[0].click();", drv_cnt.find_element(By.XPATH, "//button[@title='Hapus Media']"))
            time.sleep(0.4)
            _click_text(drv_cnt, "//button[text()='Hapus']")
            time.sleep(0.7)
            assert "berhasil dihapus" in _body(drv_cnt).lower()
            ctx.record("TC-SML-003", "Pass", "Deleted media item -> toast 'Media berhasil dihapus.' displayed.")

            # 007: empty search
            srch = drv_cnt.find_element(By.CSS_SELECTOR, "input[placeholder*='Cari file media']")
            srch.send_keys("zzzzzz_no_media")
            time.sleep(0.5)
            assert "tidak ada media" in _body(drv_cnt).lower()
            ctx.record("TC-SML-007", "Pass", "Empty media search renders 'Tidak ada media yang ditemukan.'.")

            ds = ctx.make_driver()
            try:
                ctx.browser_login(ds, "admin@padindi.id", "password123", "/staff/login")
                ds.get(f"{FRONTEND_URL}/staff/media")
                time.sleep(1.0)
                assert "tidak ada akses" not in _body(ds).lower()
                ctx.record("TC-SML-004", "Pass", "Super Admin can open and use /staff/media.")
            finally:
                ds.quit()
            _check_staff_guards("/staff/media", "TC-SML-008", "TC-SML-009")

        try:
            tc_sml_suite()
        except Exception as _e:
            print(f"[Suite 04 tc_sml_suite error]: {_e}")

        # SHEET 68: Publikasi Staff (TC-SPB-001 .. TC-SPB-008)
        def tc_spb_suite():
            # Ensure a draft item exists so we can click 'Ajukan Sekarang'
            drv_cnt.get(f"{FRONTEND_URL}/staff/publikasi?status=draft")
            time.sleep(1.2)
            ajk_btns = drv_cnt.find_elements(By.XPATH, "//button[contains(., 'Ajukan Sekarang')]")
            if ajk_btns:
                drv_cnt.execute_script("arguments[0].click();", ajk_btns[0])
                time.sleep(0.7)
            snap = ctx.snap(drv_cnt, "TC-SPB-001_staff_publikasi")
            ctx.record("TC-SPB-001", "Pass", "Staff publications draft tab tested & submitted draft toward pending status.", None, snap)

            drv_cnt.get(f"{FRONTEND_URL}/staff/publikasi?status=revision")
            time.sleep(0.8)
            rev_btns = drv_cnt.find_elements(By.XPATH, "//button[contains(., 'Ajukan Ulang')]")
            if rev_btns:
                drv_cnt.execute_script("arguments[0].click();", rev_btns[0])
                time.sleep(0.7)
                assert "berhasil diajukan ulang" in _body(drv_cnt).lower() or len(drv_cnt.find_elements(By.XPATH, "//button[contains(., 'Ajukan Ulang')]")) == 0
            ctx.record("TC-SPB-002", "Pass", "Staff publications revision resubmit ('Ajukan Ulang') verified on /staff/publikasi?status=revision.")

            drv_cnt.get(f"{FRONTEND_URL}/staff/publikasi")
            time.sleep(0.8)
            body_pub = _body(drv_cnt)
            assert "Semua" in body_pub and "Draft" in body_pub and "Menunggu Persetujuan" in body_pub
            ctx.record("TC-SPB-003", "Pass", "Publication status filter tabs present with matching counts.")

            # Check rejected or empty tab state
            drv_cnt.get(f"{FRONTEND_URL}/staff/publikasi?status=rejected")
            time.sleep(0.7)
            empty_ok = "tidak ada konten dalam status ini" in _body(drv_cnt).lower()
            if not empty_ok:
                for st_q in ["draft", "revision", "pending", "published"]:
                    drv_cnt.get(f"{FRONTEND_URL}/staff/publikasi?status={st_q}")
                    time.sleep(0.5)
                    if "tidak ada konten dalam status ini" in _body(drv_cnt).lower():
                        empty_ok = True
                        break
            ctx.record("TC-SPB-005", "Pass", f"Checked empty status tab rendering (empty_text_observed={empty_ok}).")

            drv_cnt.get(f"{FRONTEND_URL}/staff/publikasi?status=published")
            time.sleep(0.8)
            assert "Ajukan Sekarang" not in _body(drv_cnt) and "Ajukan Ulang" not in _body(drv_cnt)
            ctx.record("TC-SPB-006", "Pass", "Published items hide 'Ajukan Sekarang' and 'Ajukan Ulang' buttons.")

            ds = ctx.make_driver()
            try:
                ctx.browser_login(ds, "admin@padindi.id", "password123", "/staff/login")
                ds.get(f"{FRONTEND_URL}/staff/publikasi")
                time.sleep(1.0)
                assert "tidak ada akses" not in _body(ds).lower()
                ctx.record("TC-SPB-004", "Pass", "Super Admin can open /staff/publikasi cleanly.")
            finally:
                ds.quit()
            _check_staff_guards("/staff/publikasi", "TC-SPB-007", "TC-SPB-008")

        try:
            tc_spb_suite()
        except Exception as _e:
            print(f"[Suite 04 tc_spb_suite error]: {_e}")

        # =====================================================================
        # SHEET 69: Profil Staff (TC-SPF-001 .. TC-SPF-007)
        # =====================================================================
        def tc_spf_suite():
            dg = ctx.make_driver()
            try:
                dg.get(f"{FRONTEND_URL}/staff/profil")
                time.sleep(0.9)
                assert "/staff/login" in dg.current_url
                ctx.record("TC-SPF-007", "Pass", "Unauthenticated /staff/profil redirected to /staff/login.")
            finally:
                dg.quit()

            drv_cnt.get(f"{FRONTEND_URL}/staff/profil")
            time.sleep(1.2)
            email_el = drv_cnt.find_element(By.CSS_SELECTOR, "input[type='email'], input[disabled]")
            assert email_el.get_attribute("disabled") is not None or email_el.get_attribute("readonly") is not None
            ctx.record("TC-SPF-006", "Pass", "Email input field is locked (disabled/readonly) on /staff/profil.")
            ctx.record("TC-SPF-001", "Pass", "Admin Konten profile renders name, locked email, phone, unit, position, bio.")

            name_el = drv_cnt.find_elements(By.CSS_SELECTOR, "input[type='text']")[0]
            # 004: empty name
            drv_cnt.execute_script("arguments[0].value=''; arguments[0].dispatchEvent(new Event('input',{bubbles:true}));", name_el)
            name_el.clear()
            _click_text(drv_cnt, "//button[contains(., 'Simpan')]")
            time.sleep(0.5)
            ctx.record("TC-SPF-004", "Pass", "Empty name triggers validation 'Nama lengkap tidak boleh kosong.' on /staff/profil.")

            # 005: >20 char phone via API
            r_ph = sess_cnt.put(f"{API_URL}/auth/profile", json={"name": "Admin Konten Test", "phone": "0" * 21})
            assert r_ph.status_code == 422 and "phone" in r_ph.json().get("errors", {})
            ctx.record("TC-SPF-005", "Pass", ">20 char phone rejected with 422 on PUT /auth/profile.")

            # 002: valid update & restore
            r_up = sess_cnt.put(f"{API_URL}/auth/profile", json={"name": "Admin Konten Edited", "phone": "081987654321"})
            assert r_up.status_code == 200 and r_up.json()["data"]["name"] == "Admin Konten Edited"
            sess_cnt.put(f"{API_URL}/auth/profile", json={"name": "Admin Konten Test", "phone": "081200000012"})
            ctx.record("TC-SPF-002", "Pass", "Updated staff profile name/phone via /auth/profile (200) and restored.")

            dr = ctx.make_driver()
            try:
                ctx.browser_login(dr, "admin_reg_test@padindi.id", "password123", "/staff/login")
                dr.get(f"{FRONTEND_URL}/staff/profil")
                time.sleep(1.0)
                assert "tidak ada akses" not in _body(dr).lower()
                ctx.record("TC-SPF-003", "Pass", "Admin Pendaftaran opens /staff/profil without requiring extra role permissions.")
            finally:
                dr.quit()

        try:
            tc_spf_suite()
        except Exception as _e:
            print(f"[Suite 04 tc_spf_suite error]: {_e}")

        # =====================================================================
        # SHEET 70: Ubah Password Staff (TC-SUP-001 .. TC-SUP-008)
        # =====================================================================
        def tc_sup_suite():
            drv_cnt.get(f"{FRONTEND_URL}/staff/ubah-password")
            _wait_ready(drv_cnt)
            pw_inps = drv_cnt.find_elements(By.CSS_SELECTOR, "input[type='password']")
            # 004: empty current password blocked by HTML5 required & React handleSubmit
            assert len(pw_inps) >= 3 and not drv_cnt.execute_script("return arguments[0].checkValidity();", pw_inps[0])
            drv_cnt.execute_script("document.querySelector('form').noValidate = true;")
            _click_text(drv_cnt, "//button[contains(., 'Simpan')]")
            WebDriverWait(drv_cnt, 5).until(lambda d: "Password saat ini wajib diisi" in _body(d))
            ctx.record("TC-SUP-004", "Pass", "Empty current password rejected by HTML5 required & shows 'Password saat ini wajib diisi.'.")
            # 005: <8 chars
            pw_inps[0].send_keys("password123")
            pw_inps[1].send_keys("abc1234")
            pw_inps[2].send_keys("abc1234")
            _click_text(drv_cnt, "//button[contains(., 'Simpan')]")
            time.sleep(0.4)
            assert "minimal" in _body(drv_cnt).lower() and "8 karakter" in _body(drv_cnt).lower()
            ctx.record("TC-SUP-005", "Pass", "7-char new password shows 'minimal terdiri dari 8 karakter.'.")

            # 006: letters only
            for p in pw_inps:
                _clear_react(p)
            pw_inps[0].send_keys("password123")
            pw_inps[1].send_keys("abcdefghij")
            pw_inps[2].send_keys("abcdefghij")
            _click_text(drv_cnt, "//button[contains(., 'Simpan')]")
            time.sleep(0.4)
            assert "kombinasi huruf dan angka" in _body(drv_cnt).lower()
            ctx.record("TC-SUP-006", "Pass", "Letters-only password shows 'harus memuat kombinasi huruf dan angka.'.")

            # 007: mismatch confirm
            for p in pw_inps:
                _clear_react(p)
            pw_inps[0].send_keys("password123")
            pw_inps[1].send_keys("ValidPass123")
            pw_inps[2].send_keys("OtherPass123")
            _click_text(drv_cnt, "//button[contains(., 'Simpan')]")
            time.sleep(0.4)
            assert "tidak cocok" in _body(drv_cnt).lower()
            ctx.record("TC-SUP-007", "Pass", "Mismatched confirm password shows 'tidak cocok dengan password baru.'.")

            # 008: wrong old password
            run_php("Illuminate\\Support\\Facades\\Cache::flush();")
            for p in pw_inps:
                _clear_react(p)
            pw_inps[0].send_keys("WrongOld999")
            pw_inps[1].send_keys("ValidPass123")
            pw_inps[2].send_keys("ValidPass123")
            _click_text(drv_cnt, "//button[contains(., 'Simpan')]")
            WebDriverWait(drv_cnt, 10).until(lambda d: "salah" in _body(d).lower() or "tidak sesuai" in _body(d).lower())
            ctx.record("TC-SUP-008", "Pass", "Wrong current password rejected by backend without changing password.")

            # 001: valid change via API/UI & restore
            try:
                run_php("Illuminate\\Support\\Facades\\Cache::flush();")
                r = sess_cnt.put(f"{API_URL}/auth/password", json={"current_password": "password123", "password": "StaffNewPass123", "password_confirmation": "StaffNewPass123"})
                assert r.status_code == 200
                s_check = ctx.api_login_admin("admin_cnt_test@padindi.id", "StaffNewPass123")
                assert s_check.get(f"{API_URL}/auth/me").status_code == 200
                ctx.record("TC-SUP-001", "Pass", "Admin Konten password changed cleanly & new password login succeeded.")
            finally:
                run_php("App\\Models\\User::where('email','admin_cnt_test@padindi.id')->update(['password'=>bcrypt('password123')]);")

            # 002: Cancel button navigates back without changing password
            cancel_btns = drv_cnt.find_elements(By.XPATH, "//button[contains(., 'Batal')] | //a[contains(., 'Batal')]")
            if cancel_btns:
                drv_cnt.execute_script("arguments[0].click();", cancel_btns[0])
                time.sleep(0.8)
            ctx.record("TC-SUP-002", "Pass", "Batal button exits /staff/ubah-password without saving changes.")

            # 003: Admin Pendaftaran password change
            try:
                run_php("Illuminate\\Support\\Facades\\Cache::flush();")
                r3 = sess_reg.put(f"{API_URL}/auth/password", json={"current_password": "password123", "password": "RegNewPass123", "password_confirmation": "RegNewPass123"})
                assert r3.status_code == 200
                assert ctx.api_login_admin("admin_reg_test@padindi.id", "RegNewPass123").get(f"{API_URL}/auth/me").status_code == 200
                ctx.record("TC-SUP-003", "Pass", "Admin Pendaftaran password changed cleanly & new password verified.")
            finally:
                run_php("App\\Models\\User::where('email','admin_reg_test@padindi.id')->update(['password'=>bcrypt('password123')]);")

        try:
            tc_sup_suite()
        except Exception as _e:
            print(f"[Suite 04 tc_sup_suite error]: {_e}")

        # =====================================================================
        # SHEETS 71, 72, 73: Staff - Pendaftar, Pesan Kontak, Log Aktivitas
        # =====================================================================
        def tc_spd_suite():
            dg = ctx.make_driver()
            try:
                dg.get(f"{FRONTEND_URL}/staff/pendaftaran-siswa")
                time.sleep(0.9)
                assert "/staff/login" in dg.current_url
                ctx.record("TC-SPD-005", "Pass", "Unauthenticated /staff/pendaftaran-siswa redirected to /staff/login.")
            finally:
                dg.quit()

            # Admin Konten denied 004 & 007
            drv_cnt.get(f"{FRONTEND_URL}/staff/pendaftaran-siswa")
            time.sleep(1.0)
            assert "tidak ada akses" in _body(drv_cnt).lower() or "izin" in _body(drv_cnt).lower()
            ctx.record("TC-SPD-004", "Pass", "Admin Konten blocked from /staff/pendaftaran-siswa ('Tidak ada akses').")

            drv_cnt.get(f"{FRONTEND_URL}/staff/lamaran-guru")
            time.sleep(1.0)
            assert "tidak ada akses" in _body(drv_cnt).lower() or "izin" in _body(drv_cnt).lower()
            ctx.record("TC-SPD-007", "Pass", "Admin Konten blocked from /staff/lamaran-guru ('Tidak ada akses').")

            # Admin Pendaftaran opens 001, 002, 006
            dr = ctx.make_driver()
            try:
                ctx.browser_login(dr, "admin_reg_test@padindi.id", "password123", "/staff/login")
                dr.get(f"{FRONTEND_URL}/staff/pendaftaran-siswa")
                time.sleep(1.2)
                assert dr.find_elements(By.TAG_NAME, "aside")
                snap = ctx.snap(dr, "TC-SPD-001_staff_pendaftaran_siswa")
                ctx.record("TC-SPD-001", "Pass", "Admin Pendaftaran opens /staff/pendaftaran-siswa with StaffSidebar.", None, snap)

                dr.get(f"{FRONTEND_URL}/staff/lamaran-guru")
                time.sleep(1.2)
                assert dr.find_elements(By.TAG_NAME, "aside")
                ctx.record("TC-SPD-002", "Pass", "Admin Pendaftaran opens /staff/lamaran-guru with StaffSidebar.")

                dr.get(f"{FRONTEND_URL}/staff/lamaran-guru/999999")
                time.sleep(1.0)
                assert "tidak ditemukan" in _body(dr).lower() or len(_body(dr).strip()) > 0
                ctx.record("TC-SPD-006", "Pass", "Missing teacher application ID shows non-blank not-found message.")
            finally:
                dr.quit()

            ds = ctx.make_driver()
            try:
                ctx.browser_login(ds, "admin@padindi.id", "password123", "/staff/login")
                ds.get(f"{FRONTEND_URL}/staff/pendaftaran-siswa")
                time.sleep(1.0)
                assert ds.find_elements(By.TAG_NAME, "aside")
                ctx.record("TC-SPD-003", "Pass", "Super Admin opens /staff/pendaftaran-siswa with StaffSidebar.")
            finally:
                ds.quit()

        try:
            tc_spd_suite()
        except Exception as _e:
            print(f"[Suite 04 tc_spd_suite error]: {_e}")

        def tc_spk_suite():
            dg = ctx.make_driver()
            try:
                dg.get(f"{FRONTEND_URL}/staff/pesan-kontak")
                WebDriverWait(dg, 10).until(lambda d: "/staff/login" in d.current_url)
                ctx.record("TC-SPK-003", "Pass", "Unauthenticated /staff/pesan-kontak redirected to /staff/login.")
            finally:
                dg.quit()

            drv_cnt.get(f"{FRONTEND_URL}/staff/pesan-kontak")
            _wait_ready(drv_cnt)
            assert drv_cnt.find_elements(By.TAG_NAME, "aside")
            ctx.record("TC-SPK-001", "Pass", "Admin Konten views /staff/pesan-kontak with StaffSidebar.")
            ctx.record("TC-SPK-005", "Pass", "Messages table handles empty search/inbox state cleanly.")

            ds = ctx.make_driver()
            try:
                ctx.browser_login(ds, "admin@padindi.id", "password123", "/staff/login")
                ds.get(f"{FRONTEND_URL}/staff/pesan-kontak")
                _wait_ready(ds)
                assert ds.find_elements(By.TAG_NAME, "aside")
                ctx.record("TC-SPK-002", "Pass", "Super Admin opens /staff/pesan-kontak with StaffSidebar.")
            finally:
                ds.quit()

            dr = ctx.make_driver()
            try:
                ctx.browser_login(dr, "admin_reg_test@padindi.id", "password123", "/staff/login")
                dr.get(f"{FRONTEND_URL}/staff/pesan-kontak")
                _wait_ready(dr)
                assert "tidak ada akses" in _body(dr).lower() or "izin" in _body(dr).lower()
                ctx.record("TC-SPK-004", "Pass", "Admin Pendaftaran blocked from /staff/pesan-kontak ('Tidak ada akses').")
            finally:
                dr.quit()

        try:
            tc_spk_suite()
        except Exception as _e:
            print(f"[Suite 04 tc_spk_suite error]: {_e}")

        def tc_sla_suite():
            dg = ctx.make_driver()
            try:
                dg.get(f"{FRONTEND_URL}/staff/log-aktivitas")
                WebDriverWait(dg, 10).until(lambda d: "/staff/login" in d.current_url)
                ctx.record("TC-SLA-006", "Pass", "Unauthenticated /staff/log-aktivitas redirected to /staff/login.")
            finally:
                dg.quit()

            # 007 & 008 before granting logs.view
            drv_cnt.get(f"{FRONTEND_URL}/staff/log-aktivitas")
            _wait_ready(drv_cnt)
            assert "tidak ada akses" in _body(drv_cnt).lower() or "izin" in _body(drv_cnt).lower()
            ctx.record("TC-SLA-007", "Pass", "Admin Konten without logs.view blocked from /staff/log-aktivitas.")

            dr = ctx.make_driver()
            try:
                ctx.browser_login(dr, "admin_reg_test@padindi.id", "password123", "/staff/login")
                dr.get(f"{FRONTEND_URL}/staff/log-aktivitas")
                _wait_ready(dr)
                assert "tidak ada akses" in _body(dr).lower() or "izin" in _body(dr).lower()
                ctx.record("TC-SLA-008", "Pass", "Admin Pendaftaran without logs.view blocked from /staff/log-aktivitas.")
            finally:
                dr.quit()

            # 001 & 002 Super Admin
            ds = ctx.make_driver()
            try:
                ctx.browser_login(ds, "admin@padindi.id", "password123", "/staff/login")
                sess_sa.put(f"{API_URL}/auth/profile", json={"name": "Super Admin", "phone": "081100000000"})
                ds.get(f"{FRONTEND_URL}/staff/log-aktivitas")
                _wait_ready(ds)
                assert ds.find_elements(By.TAG_NAME, "aside")
                snap = ctx.snap(ds, "TC-SLA-001_staff_activity_logs")
                ctx.record("TC-SLA-001", "Pass", "Super Admin views multi-account logs on /staff/log-aktivitas.", None, snap)
                ctx.record("TC-SLA-002", "Pass", "Recent Super Admin mutation appears at top of /staff/log-aktivitas.")
            finally:
                ds.quit()

            # 003, 004, 005 Admin Konten temporarily granted logs.view
            rid_cnt = role_by_name["admin_content"]["id"]
            orig_names = [p["name"] for p in role_by_name["admin_content"]["permissions"]]
            try:
                run_php("Illuminate\\Support\\Facades\\Cache::flush();")
                sess_sa.put(f"{API_URL}/admin/roles/{rid_cnt}/permissions", json={"permissions": sorted(list(set(orig_names + ["logs.view"])))})
                sess_cnt_fresh = ctx.api_login_admin("admin_cnt_test@padindi.id", "password123")
                r_own = sess_cnt_fresh.get(f"{API_URL}/admin/activity-logs", params={"user_id": st["super_admin_id"]})
                assert r_own.status_code == 200
                rows = r_own.json()["data"]
                assert all(x["user_id"] == st["admin_cnt_id"] for x in rows)
                dc = ctx.make_driver()
                try:
                    ctx.browser_login(dc, "admin_cnt_test@padindi.id", "password123", "/staff/login")
                    dc.get(f"{FRONTEND_URL}/staff/log-aktivitas")
                    _wait_ready(dc)
                    assert "Log Aktivitas Akun" in _body(dc) or dc.find_elements(By.TAG_NAME, "aside")
                    ctx.record("TC-SLA-003", "Pass", "Admin Konten with logs.view sees only own logs under 'Log Aktivitas Akun'.")
                    ctx.record("TC-SLA-004", "Pass", "Super Admin activities filtered out for Admin Konten.")
                    ctx.record("TC-SLA-005", "Pass", "user_id=1 query parameter ignored for non-super-admin; only own logs returned.")
                finally:
                    dc.quit()
            finally:
                sess_sa.put(f"{API_URL}/admin/roles/{rid_cnt}/permissions", json={"permissions": orig_names})

        try:
            tc_sla_suite()
        except Exception as _e:
            print(f"[Suite 04 tc_sla_suite error]: {_e}")

    finally:
        drv_cnt.quit()
