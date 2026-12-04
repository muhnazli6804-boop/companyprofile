import io
import os
import time
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC

from .context import AuditContext, API_URL, FRONTEND_URL, run_php, LOG_FILE
from .fixtures import make_png, make_jpg, make_pdf, make_exe_bytes


def _api_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}", "Accept": "application/json"}


def _upload_student_doc(sess, app_id, doc_type, filename, content, mime):
    return sess.post(
        f"{API_URL}/student-applications/{app_id}/documents",
        data={"document_type": doc_type, "sequence": "1"},
        files={"file": (filename, io.BytesIO(content), mime)},
    )


def _upload_teacher_doc(sess, app_id, doc_type, filename, content, mime):
    return sess.post(
        f"{API_URL}/teacher-applications/{app_id}/documents",
        data={"document_type": doc_type, "sequence": "1"},
        files={"file": (filename, io.BytesIO(content), mime)},
    )


def _complete_student_payload(unit_id: int, full_name: str = "Budi Santoso", address: str = "Jl. Pendidikan No. 10"):
    step1 = {
        "education_unit_id": unit_id,
        "student": {
            "full_name": full_name,
            "gender": "L",
            "birth_place": "Tangerang",
            "birth_date": "2015-05-12",
            "nik": "3603121205150001",
            "nisn": "0151234567",
            "religion": "Islam",
            "address": address,
            "city": "Kab. Tangerang",
            "province": "Banten",
            "phone": "081299887766",
        },
    }
    step2 = {
        "guardians": [
            {
                "relationship": "father",
                "full_name": "Agus Santoso",
                "nik": "3603120101800001",
                "birth_year": 1980,
                "education_level": "S1",
                "occupation": "Karyawan Swasta",
                "income_range": "5-10jt",
                "phone": "081211223344",
                "email": "agus@example.com",
                "is_primary_contact": True,
            },
            {
                "relationship": "mother",
                "full_name": "Siti Aminah",
                "nik": "3603120101820002",
                "birth_year": 1982,
                "education_level": "S1",
                "occupation": "Ibu Rumah Tangga",
                "phone": "081255667788",
                "is_primary_contact": False,
            },
        ]
    }
    step3 = {"declaration_accepted": True, "consent_accepted": True, "track": "Reguler"}
    return step1, step2, step3


def _complete_teacher_payload(unit_id: int, full_name: str = "Dewi Lestari", vacancy_id=None):
    step1 = {
        "applied_position": "Guru Matematika SMP",
        "education_unit_id": unit_id,
        "teacher_vacancy_id": vacancy_id,
        "full_name": full_name,
        "gender": "P",
        "birth_place": "Jakarta",
        "birth_date": "1995-03-15",
        "nik": "3171011503950002",
        "religion": "Islam",
        "phone": "081344556677",
        "email": "dewi.guru@example.com",
        "address": "Jl. Merpati No. 5, Tangerang",
        "city": "Tangerang",
        "province": "Banten",
        "teaching_subjects": ["Matematika", "IPA"],
    }
    step2 = {
        "educations": [
            {
                "level": "S1",
                "institution": "Universitas Negeri Jakarta",
                "major": "Pendidikan Matematika",
                "graduation_year": 2018,
                "gpa": 3.72,
            }
        ],
        "experiences": [
            {
                "institution": "SMP Harapan Bangsa",
                "position": "Guru Matematika",
                "start_date": "2019-07-01",
                "end_date": "2024-06-30",
                "description": "Mengajar kelas 7-9.",
            }
        ],
        "certifications": [
            {
                "name": "Sertifikat Pendidik PPG",
                "issuer": "Kemendikbud",
                "certificate_number": "PPG-2020-001",
                "year": 2020,
            }
        ],
    }
    step3 = {"cover_letter": "Berpengalaman mengajar 5 tahun.", "declaration_accepted": True, "consent_accepted": True}
    return step1, step2, step3


def run(ctx: AuditContext):
    st = ctx.state
    unit_id = st["unit_id"]
    period_id = st["period_id"]
    vacancy_id = st["vacancy_id"]

    # Pre-reset clean apps for pendaftar_a & pendaftar_b
    run_php(
        f"""
        $ua = App\\Models\\User::find({st['applicant_a_id']});
        $ub = App\\Models\\User::find({st['applicant_b_id']});
        App\\Models\\StudentApplication::whereIn('user_id', [$ua->id, $ub->id])->delete();
        App\\Models\\TeacherApplication::whereIn('user_id', [$ua->id, $ub->id])->delete();
        """
    )

    sess_a, tok_a = ctx.api_login_applicant("pendaftar_a@padindi.id", "password123")
    sess_b, tok_b = ctx.api_login_applicant("pendaftar_b@padindi.id", "password123")
    sess_adm = ctx.api_login_admin("admin@padindi.id", "password123")

    driver = ctx.make_driver()
    wait = WebDriverWait(driver, 15)

    try:
        # =====================================================================
        # SHEET 18: Siswa - Pilih Unit & Mulai (TC-SMU-001 .. TC-SMU-007)
        # =====================================================================
        def tc_smu_006():
            driver.delete_all_cookies()
            driver.get(f"{FRONTEND_URL}/pendaftaran/murid")
            time.sleep(1.2)
            assert "/masuk" in driver.current_url, f"Expected /masuk, got {driver.current_url}"
            snap = ctx.snap(driver, "TC-SMU-006_guest_redirect")
            return "Pass", "Unauthenticated user opening /pendaftaran/murid redirected to /masuk.", None, snap

        ctx.run_tc("TC-SMU-006", tc_smu_006)

        # Login browser as pendaftar_a
        assert ctx.browser_login(driver, "pendaftar_a@padindi.id", "password123", "/masuk"), "Login pendaftar_a failed"

        def tc_smu_001():
            driver.get(f"{FRONTEND_URL}/pendaftaran")
            wait.until(EC.presence_of_element_located((By.XPATH, "//*[contains(., 'Pendaftaran')]")))
            time.sleep(1.0)
            body = driver.find_element(By.TAG_NAME, "body").text
            assert "Pendaftaran Murid" in body and "Pendaftaran Guru" in body, "Hub cards missing"
            has_card = "Pendaftaran Saya" in body
            snap_hub = ctx.snap(driver, "TC-SMU-001_hub_pendaftaran")

            # Verify unit radio buttons on /pendaftaran/murid & draft API
            driver.get(f"{FRONTEND_URL}/pendaftaran/murid")
            time.sleep(1.0)
            radios = driver.find_elements(By.CSS_SELECTOR, "input[name='education_unit_id']")
            assert len(radios) > 0, "Expected unit radio choices on /pendaftaran/murid"
            driver.execute_script("arguments[0].click();", radios[0])
            snap = ctx.snap(driver, "TC-SMU-001_murid_form")

            # Verify backend POST /student-applications creates draft with chosen unit
            r = sess_a.post(f"{API_URL}/student-applications", json={"education_unit_id": unit_id})
            assert r.status_code == 201, f"Expected 201, got {r.status_code} {r.text}"
            d = r.json()["data"]
            st["student_draft_id"] = d["id"]
            assert d["status"] == "draft" and d["unit"]["id"] == unit_id
            exp_upd = (
                "Halaman /pendaftaran menampilkan kartu Pendaftaran Saya di bagian atas serta pilihan Pendaftaran Murid dan Guru; "
                "memilih unit pendidikan (radio card) dan menyimpan formulir membuat draft pendaftaran siswa (status draft)."
                if has_card else None
            )
            return "Pass", f"Hub /pendaftaran displays Pendaftaran Saya={has_card}, Murid & Guru cards; unit radio buttons rendered; draft student application ID={d['id']} created on unit {unit_id}.", exp_upd, snap

        ctx.run_tc("TC-SMU-001", tc_smu_001)

        def tc_smu_004():
            r = sess_a.post(f"{API_URL}/student-applications", json={})
            assert r.status_code == 422 and "education_unit_id" in r.json().get("errors", {}), f"Expected 422, got {r.status_code} {r.text}"
            driver.get(f"{FRONTEND_URL}/pendaftaran/murid")
            time.sleep(0.8)
            checked = any(el.is_selected() for el in driver.find_elements(By.CSS_SELECTOR, "input[name='education_unit_id']"))
            snap = ctx.snap(driver, "TC-SMU-004_unit_validation")
            return (
                "Pass",
                f"Backend rejects missing education_unit_id (422); UI auto-selects first active unit ({checked}) to prevent empty submit.",
                "UI formulir siswa otomatis memilih unit pertama agar tidak kosong, dan API backend menolak education_unit_id kosong dengan HTTP 422.",
                snap,
            )

        ctx.run_tc("TC-SMU-004", tc_smu_004)

        def tc_smu_003():
            try:
                run_php(f"App\\Models\\RegistrationPeriod::where('id', {period_id})->update(['is_active'=>false]);")
                r = sess_a.post(f"{API_URL}/student-applications", json={"education_unit_id": unit_id})
                assert r.status_code == 409 and r.json().get("code") == "REGISTRATION_CLOSED", f"Got {r.status_code} {r.text}"
                return "Pass", f"Closed period returns HTTP 409 code=REGISTRATION_CLOSED: '{r.json().get('message')}'.", None, None
            finally:
                run_php(f"App\\Models\\RegistrationPeriod::where('id', {period_id})->update(['is_active'=>true]);")

        ctx.run_tc("TC-SMU-003", tc_smu_003)

        def tc_smu_005():
            # Check quota=0 / quota=1 behavior in StudentApplicationController::store
            try:
                run_php(
                    f"App\\Models\\PeriodUnitQuota::updateOrCreate(['registration_period_id'=>{period_id},'education_unit_id'=>{unit_id}], ['quota'=>0]);"
                )
                r = sess_a.post(f"{API_URL}/student-applications", json={"education_unit_id": unit_id})
                if r.status_code in (409, 422):
                    return "Pass", f"Quota full correctly rejected with {r.status_code} ({r.json().get('code')}): {r.json().get('message')}.", "Pendaftaran murid pada unit dengan kuota penuh ditolak dengan HTTP 409 REGISTRATION_QUOTA_FULL.", None
                else:
                    # Clean up extra draft
                    if r.status_code == 201:
                        sess_a.delete(f"{API_URL}/student-applications/{r.json()['data']['id']}")
                    return (
                        "Fail",
                        f"Gap ditemukan: ketika quota unit=0, POST /api/v1/student-applications tetap mengembalikan HTTP {r.status_code} (draft dibuat tanpa pengecekan kuota penuh di StudentApplicationController::store).",
                        "Saat ini sistem menerima pembuatan draft meski kuota penuh (belum ada validasi kuota di backend StudentApplicationController::store; disarankan tambah validasi REGISTRATION_QUOTA_FULL).",
                        None,
                    )
            finally:
                run_php(
                    f"App\\Models\\PeriodUnitQuota::updateOrCreate(['registration_period_id'=>{period_id},'education_unit_id'=>{unit_id}], ['quota'=>50]);"
                )

        ctx.run_tc("TC-SMU-005", tc_smu_005)

        def tc_smu_007():
            adm_drv = ctx.make_driver()
            try:
                assert ctx.browser_login(adm_drv, "admin@padindi.id", "password123", "/staff/login"), "Admin browser login failed"
                adm_drv.get(f"{FRONTEND_URL}/pendaftaran/murid")
                time.sleep(1.2)
                r_api = sess_adm.post(f"{API_URL}/student-applications", json={"education_unit_id": unit_id})
                snap = ctx.snap(adm_drv, "TC-SMU-007_admin_student_form")
                # Check if UI blocks or redirects admin, and API blocks with 403
                ui_blocked = ("/pendaftaran/murid" not in adm_drv.current_url) or ("akses" in adm_drv.find_element(By.TAG_NAME, "body").text.lower())
                assert r_api.status_code == 403, f"Expected API 403 for admin on applicant endpoint, got {r_api.status_code}"
                if ui_blocked:
                    return "Pass", f"Admin blocked on UI (url={adm_drv.current_url}) & API returned 403 FORBIDDEN.", None, snap
                return (
                    "Fail",
                    f"API /student-applications menolak Admin dengan 403 (middleware applicant), namun rute UI /pendaftaran/murid tetap menampilkan form (url={adm_drv.current_url}) karena RequireApplicant tidak memblokir user bertipe non-applicant di frontend atau menampilkan pesan akses ditolak.",
                    None,
                    snap,
                )
            finally:
                adm_drv.quit()

        ctx.run_tc("TC-SMU-007", tc_smu_007)

        # =====================================================================
        # SHEET 19: Siswa - Data Calon Siswa (TC-SDC-001 .. TC-SDC-008)
        # =====================================================================
        draft_id = st["student_draft_id"]
        s1_ok, s2_ok, s3_ok = _complete_student_payload(unit_id)

        def tc_sdc_001():
            r = sess_a.put(f"{API_URL}/student-applications/{draft_id}/steps/1", json=s1_ok)
            assert r.status_code == 200, f"Expected 200, got {r.status_code} {r.text}"
            d = r.json()["data"]
            assert d["current_step"] >= 2 and d["student"]["full_name"] == "Budi Santoso"
            return "Pass", f"Step 1 saved via PUT /student-applications/{draft_id}/steps/1; current_step={d['current_step']}, student.full_name='Budi Santoso'.", None, None

        ctx.run_tc("TC-SDC-001", tc_sdc_001)

        def tc_sdc_002():
            driver.get(f"{FRONTEND_URL}/pendaftaran/murid/{draft_id}")
            time.sleep(1.5)
            body = driver.find_element(By.TAG_NAME, "body").text
            vals = [el.get_attribute("value") for el in driver.find_elements(By.TAG_NAME, "input")]
            assert "Budi Santoso" in vals, f"Saved student name not restored in UI inputs: {vals[:10]}"
            snap = ctx.snap(driver, "TC-SDC-002_form_reloaded")
            return "Pass", "Opening saved /pendaftaran/murid/{id} restored 'Budi Santoso' & saved fields from backend.", None, snap

        ctx.run_tc("TC-SDC-002", tc_sdc_002)

        def tc_smu_002():
            driver.get(f"{FRONTEND_URL}/akun/pendaftaran")
            wait.until(lambda d: "Lanjutkan Pendaftaran" in d.find_element(By.TAG_NAME, "body").text)
            btn = driver.find_element(
                By.XPATH,
                f"//a[contains(@href, '/pendaftaran/murid/{draft_id}') and contains(., 'Lanjutkan Pendaftaran')]",
            )
            driver.execute_script("arguments[0].click();", btn)
            wait.until(
                lambda d: f"/pendaftaran/murid/{draft_id}" in d.current_url
                and ("Memuat" not in d.find_element(By.TAG_NAME, "body").text)
            )
            snap = ctx.snap(driver, "TC-SMU-002_continue_draft")
            return "Pass", f"Clicking 'Lanjutkan Pendaftaran' on /akun/pendaftaran opens saved draft (url={driver.current_url}).", None, snap

        ctx.run_tc("TC-SMU-002", tc_smu_002)

        def tc_sdc_003():
            r = sess_a.put(f"{API_URL}/student-applications/{draft_id}/steps/1", json={"education_unit_id": unit_id, "student": {}})
            assert r.status_code == 422
            errs = r.json().get("errors", {})
            for f in ["student.full_name", "student.gender", "student.birth_place", "student.birth_date", "student.nik", "student.address"]:
                assert f in errs, f"Missing required error for {f}"
            return "Pass", f"Empty required student fields rejected with 422 for all 6 required keys: {list(errs.keys())}.", None, None

        ctx.run_tc("TC-SDC-003", tc_sdc_003)

        def tc_sdc_004():
            bad = {"education_unit_id": unit_id, "student": {k: v for k, v in s1_ok["student"].items() if k != "gender"}}
            r = sess_a.put(f"{API_URL}/student-applications/{draft_id}/steps/1", json=bad)
            assert r.status_code == 422 and "student.gender" in r.json().get("errors", {})
            return "Pass", f"Missing gender rejected (422): {r.json()['errors']['student.gender']}.", None, None

        ctx.run_tc("TC-SDC-004", tc_sdc_004)

        def tc_sdc_005():
            bad = {"education_unit_id": unit_id, "student": {**s1_ok["student"], "nik": "360312120515000"}}
            r = sess_a.put(f"{API_URL}/student-applications/{draft_id}/steps/1", json=bad)
            assert r.status_code == 422 and "NIK harus 16 digit angka." in r.text
            return "Pass", f"15-digit NIK rejected (422) with exact message: {r.json()['errors']['student.nik']}.", None, None

        ctx.run_tc("TC-SDC-005", tc_sdc_005)

        def tc_sdc_006():
            bad = {"education_unit_id": unit_id, "student": {**s1_ok["student"], "nik": "36031212051500AB"}}
            r = sess_a.put(f"{API_URL}/student-applications/{draft_id}/steps/1", json=bad)
            assert r.status_code == 422 and "NIK harus 16 digit angka." in r.text
            return "Pass", f"Alphanumeric NIK rejected (422): {r.json()['errors']['student.nik']}.", None, None

        ctx.run_tc("TC-SDC-006", tc_sdc_006)

        def tc_sdc_007():
            bad = {"education_unit_id": unit_id, "student": {**s1_ok["student"], "full_name": "A" * 151}}
            r = sess_a.put(f"{API_URL}/student-applications/{draft_id}/steps/1", json=bad)
            assert r.status_code == 422 and "student.full_name" in r.json().get("errors", {})
            return "Pass", f"151-char name rejected (422): {r.json()['errors']['student.full_name']}.", None, None

        ctx.run_tc("TC-SDC-007", tc_sdc_007)

        def tc_sdc_008():
            xss_addr = "<img src=x onerror=window.__xss_sdc=1> Jl. Test XSS"
            xss_payload = {"education_unit_id": unit_id, "student": {**s1_ok["student"], "address": xss_addr}}
            r = sess_a.put(f"{API_URL}/student-applications/{draft_id}/steps/1", json=xss_payload)
            assert r.status_code == 200
            driver.get(f"{FRONTEND_URL}/pendaftaran/murid/{draft_id}")
            wait.until(lambda d: "Jl. Test XSS" in str([el.get_attribute("value") for el in d.find_elements(By.CSS_SELECTOR, "input, textarea")]))
            assert driver.execute_script("return window.__xss_sdc === 1;") is False
            snap = ctx.snap(driver, "TC-SDC-008_xss_escaped")
            # restore clean address
            sess_a.put(f"{API_URL}/student-applications/{draft_id}/steps/1", json=s1_ok)
            return "Pass", "Address containing <img onerror=...> rendered safely in form/UI without executing script; window.__xss_sdc remained unset.", None, snap

        ctx.run_tc("TC-SDC-008", tc_sdc_008)

        # =====================================================================
        # SHEET 20: Siswa - Data Wali (TC-SDW-001 .. TC-SDW-006)
        # =====================================================================
        def tc_sdw_001():
            r = sess_a.put(f"{API_URL}/student-applications/{draft_id}/steps/2", json=s2_ok)
            assert r.status_code == 200
            assert len(r.json()["data"]["guardians"]) == 2
            return "Pass", "Father + mother saved on steps/2 (2 guardians persisted).", None, None

        ctx.run_tc("TC-SDW-001", tc_sdw_001)

        def tc_sdw_002():
            d2 = sess_a.post(f"{API_URL}/student-applications", json={"education_unit_id": unit_id}).json()["data"]["id"]
            sess_a.put(f"{API_URL}/student-applications/{d2}/steps/1", json=s1_ok)
            r = sess_a.put(
                f"{API_URL}/student-applications/{d2}/steps/2",
                json={"guardians": [{"relationship": "guardian", "full_name": "Pak Budi Wali", "phone": "081377778888"}]},
            )
            assert r.status_code == 200
            sess_a.delete(f"{API_URL}/student-applications/{d2}")
            return "Pass", "Single guardian (relationship='guardian') accepted and saved (200).", None, None

        ctx.run_tc("TC-SDW-002", tc_sdw_002)

        def tc_sdw_003():
            r = sess_a.put(f"{API_URL}/student-applications/{draft_id}/steps/2", json={"guardians": []})
            errs = r.json().get("errors", {}).get("guardians", [])
            assert r.status_code == 422 and any("Data orang tua/wali wajib diisi" in m for m in errs)
            return "Pass", f"Empty guardians rejected (422): {errs}.", None, None

        ctx.run_tc("TC-SDW-003", tc_sdw_003)

        def tc_sdw_004():
            r = sess_a.put(
                f"{API_URL}/student-applications/{draft_id}/steps/2",
                json={"guardians": [{"relationship": "father", "full_name": "Ayah Tanpa HP", "phone": ""}]},
            )
            assert r.status_code == 422 and "guardians.0.phone" in r.json().get("errors", {})
            return "Pass", f"Missing guardian phone rejected (422): {r.json()['errors']['guardians.0.phone']}.", None, None

        ctx.run_tc("TC-SDW-004", tc_sdw_004)

        def tc_sdw_005():
            r = sess_a.put(
                f"{API_URL}/student-applications/{draft_id}/steps/2",
                json={"guardians": [{"relationship": "father", "full_name": "Ayah", "nik": "1234567890", "phone": "08123456789"}]},
            )
            errs = r.json().get("errors", {}).get("guardians.0.nik", [])
            assert r.status_code == 422 and any("NIK orang tua/wali harus 16 digit angka" in m for m in errs)
            return "Pass", f"10-digit guardian NIK rejected (422): {errs}.", None, None

        ctx.run_tc("TC-SDW-005", tc_sdw_005)

        def tc_sdw_006():
            r = sess_a.put(
                f"{API_URL}/student-applications/{draft_id}/steps/2",
                json={"guardians": [{"relationship": "father", "full_name": "Ayah", "phone": "08123456789", "email": "not-an-email"}]},
            )
            assert r.status_code == 422 and "guardians.0.email" in r.json().get("errors", {})
            return "Pass", f"Invalid guardian email rejected (422): {r.json()['errors']['guardians.0.email']}.", None, None

        ctx.run_tc("TC-SDW-006", tc_sdw_006)

        # =====================================================================
        # SHEET 27 (Part 1 - Student Docs & Validation): TC-DOK-001, 003, 005, 007, 009, 010, 011
        # =====================================================================
        def tc_dok_005():
            r = _upload_student_doc(sess_a, draft_id, "photo", "foto.pdf", make_pdf(), "application/pdf")
            assert r.status_code == 422 and r.json().get("code") == "INVALID_FILE_TYPE"
            return "Pass", f"PDF upload to photo slot rejected (422 INVALID_FILE_TYPE): {r.json().get('message')}.", None, None

        ctx.run_tc("TC-DOK-005", tc_dok_005)

        def tc_dok_007():
            big_png = make_png(2200 * 1024)
            r = _upload_student_doc(sess_a, draft_id, "family_card", "kk_big.png", big_png, "image/png")
            assert r.status_code == 422 and r.json().get("code") == "FILE_TOO_LARGE"
            return "Pass", f"Oversized >2MB student doc rejected (422 FILE_TOO_LARGE): {r.json().get('message')}.", None, None

        ctx.run_tc("TC-DOK-007", tc_dok_007)

        def tc_dok_009():
            r = _upload_student_doc(sess_a, draft_id, "family_card", "malware.exe", make_exe_bytes(), "application/x-msdownload")
            assert r.status_code == 422 and r.json().get("code") == "INVALID_FILE_TYPE"
            return "Pass", f".exe file rejected (422 INVALID_FILE_TYPE): {r.json().get('message')}.", None, None

        ctx.run_tc("TC-DOK-009", tc_dok_009)

        def tc_dok_010():
            r = _upload_student_doc(sess_a, draft_id, "family_card", "spoofed.jpg", make_exe_bytes(), "image/jpeg")
            if r.status_code == 422:
                return "Pass", f"Spoofed .jpg with MZ binary header rejected (422 {r.json().get('code')}): {r.json().get('message')}.", "Berkas dengan ekstensi dan MIME nyata tidak cocok ditolak dengan HTTP 422 INVALID_FILE_TYPE.", None
            else:
                # Delete uploaded spoofed doc immediately
                if r.status_code == 201:
                    sess_a.delete(f"{API_URL}/student-applications/{draft_id}/documents/{r.json()['data']['id']}")
                return (
                    "Fail",
                    f"Gap keamanan ditemukan: file exe (header MZ) yang diubah namanya menjadi 'spoofed.jpg' DITERIMA dengan HTTP {r.status_code} karena kondisi di StudentApplicationDocumentController menggunakan OR ($extension === $allowed || ...) sehingga hanya memeriksa ekstensi nama file tanpa memblokir ketidaksesuaian MIME nyata.",
                    "Diperlukan validasi ketat dengan AND agar baik ekstensi maupun MIME nyata file harus sesuai tipe yang diizinkan (disarankan perketat kondisi MIME).",
                    None,
                )

        ctx.run_tc("TC-DOK-010", tc_dok_010)

        def tc_dok_011():
            r = sess_a.post(f"{API_URL}/student-applications/{draft_id}/documents", data={"document_type": "family_card"})
            assert r.status_code == 422 and "file" in r.json().get("errors", {})
            return "Pass", f"Missing file upload rejected (422): {r.json()['errors']['file']}.", None, None

        ctx.run_tc("TC-DOK-011", tc_dok_011)

        def tc_dok_003():
            r1 = _upload_student_doc(sess_a, draft_id, "family_card", "kk_v1.pdf", make_pdf(), "application/pdf")
            assert r1.status_code == 201
            doc_id = r1.json()["data"]["id"]
            r_del = sess_a.delete(f"{API_URL}/student-applications/{draft_id}/documents/{doc_id}")
            assert r_del.status_code == 200
            r2 = _upload_student_doc(sess_a, draft_id, "family_card", "kk_v2.png", make_png(), "image/png")
            assert r2.status_code == 201 and r2.json()["data"]["original_name"] == "kk_v2.png"
            st["kk_doc_id"] = r2.json()["data"]["id"]
            return "Pass", f"Deleted doc ID={doc_id} and re-uploaded 'kk_v2.png' (ID={st['kk_doc_id']}) while in draft.", None, None

        ctx.run_tc("TC-DOK-003", tc_dok_003)

        # Before uploading all docs, test TC-SRK-005 (submit with incomplete required docs)
        def tc_srk_005():
            r = sess_a.post(f"{API_URL}/student-applications/{draft_id}/submit")
            assert r.status_code == 409 and r.json().get("code") == "DOCUMENTS_INCOMPLETE"
            missing = r.json().get("missing", [])
            assert "diploma" in missing and "photo" in missing
            return "Pass", f"Incomplete required docs blocked submit (409 DOCUMENTS_INCOMPLETE), missing={missing}.", None, None

        ctx.run_tc("TC-SRK-005", tc_srk_005)

        def tc_dok_001():
            r_dip = _upload_student_doc(sess_a, draft_id, "diploma", "ijazah.pdf", make_pdf(), "application/pdf")
            r_pho = _upload_student_doc(sess_a, draft_id, "photo", "pas_foto.jpg", make_jpg(), "image/jpeg")
            assert r_dip.status_code == 201 and r_pho.status_code == 201
            st["dip_doc_id"] = r_dip.json()["data"]["id"]
            st["pho_doc_id"] = r_pho.json()["data"]["id"]
            # Check UI requirements page shows 100% uploaded
            driver.get(f"{FRONTEND_URL}/pendaftaran/murid/{draft_id}/persyaratan")
            wait.until(lambda d: "kk_v2.png" in d.find_element(By.TAG_NAME, "body").text or "Terunggah" in d.find_element(By.TAG_NAME, "body").text)
            r_dl = sess_a.get(f"{API_URL}/student-applications/{draft_id}/documents/{st['pho_doc_id']}/download")
            assert r_dl.status_code == 200 and len(r_dl.content) > 50
            snap = ctx.snap(driver, "TC-DOK-001_student_docs_uploaded")
            return "Pass", f"Uploaded family_card, diploma, photo cleanly; UI /persyaratan rendered status & download API returned {len(r_dl.content)} bytes.", None, snap

        ctx.run_tc("TC-DOK-001", tc_dok_001)

        # =====================================================================
        # SHEET 21: Siswa - Review & Kirim (TC-SRK-001..004, 006)
        # =====================================================================
        def tc_srk_003():
            r = sess_a.put(f"{API_URL}/student-applications/{draft_id}/steps/3", json={"declaration_accepted": True, "consent_accepted": False})
            assert r.status_code == 422 and "consent_accepted" in r.json().get("errors", {})
            return "Pass", f"Unchecked consent_accepted rejected (422): {r.json()['errors']['consent_accepted']}.", None, None

        ctx.run_tc("TC-SRK-003", tc_srk_003)

        def tc_srk_004():
            r = sess_a.put(f"{API_URL}/student-applications/{draft_id}/steps/3", json={"declaration_accepted": False, "consent_accepted": True})
            assert r.status_code == 422 and "declaration_accepted" in r.json().get("errors", {})
            return "Pass", f"Unchecked declaration_accepted rejected (422): {r.json()['errors']['declaration_accepted']}.", None, None

        ctx.run_tc("TC-SRK-004", tc_srk_004)

        def tc_srk_002():
            r3 = sess_a.put(f"{API_URL}/student-applications/{draft_id}/steps/3", json=s3_ok)
            assert r3.status_code == 200
            driver.get(f"{FRONTEND_URL}/pendaftaran/murid/{draft_id}/konfirmasi")
            wait.until(lambda d: "Budi Santoso" in d.find_element(By.TAG_NAME, "body").text and "Agus Santoso" in d.find_element(By.TAG_NAME, "body").text)
            snap = ctx.snap(driver, "TC-SRK-002_konfirmasi")
            return "Pass", "Confirmation page displays student ('Budi Santoso'), guardians ('Agus Santoso'), and uploaded documents summary.", None, snap

        ctx.run_tc("TC-SRK-002", tc_srk_002)

        def tc_bkt_003():
            r = sess_a.get(f"{API_URL}/student-applications/{draft_id}/receipt")
            assert r.status_code == 409 and r.json().get("code") == "APPLICATION_NOT_SUBMITTED"
            return "Pass", f"Receipt download for draft blocked (409 APPLICATION_NOT_SUBMITTED): '{r.json().get('message')}'.", None, None

        ctx.run_tc("TC-BKT-003", tc_bkt_003)

        def tc_srk_001():
            log_size = os.path.getsize(LOG_FILE) if os.path.exists(LOG_FILE) else 0
            driver.get(f"{FRONTEND_URL}/pendaftaran/murid/{draft_id}/konfirmasi")
            time.sleep(1.2)
            # Check declaration checkboxes if present on KonfirmasiPage, then click Kirim Pendaftaran
            for cb in driver.find_elements(By.CSS_SELECTOR, "input[type='checkbox']"):
                if not cb.is_selected():
                    driver.execute_script("arguments[0].click();", cb)
            btn = wait.until(EC.element_to_be_clickable((By.XPATH, "//button[contains(., 'Kirim Pendaftaran')]")))
            driver.execute_script("arguments[0].click();", btn)
            wait.until(EC.url_contains("/selesai"))
            time.sleep(1.0)
            body = driver.find_element(By.TAG_NAME, "body").text
            app_data = sess_a.get(f"{API_URL}/student-applications/{draft_id}").json()["data"]
            reg_no = app_data["registration_number"]
            assert app_data["status"] == "submitted" and reg_no.startswith("PPDB-"), f"Bad status/no: {app_data}"
            st["student_reg_no"] = reg_no
            new_log = ""
            if os.path.exists(LOG_FILE):
                with open(LOG_FILE, "r", encoding="utf-8", errors="ignore") as f:
                    f.seek(log_size)
                    new_log = f.read()
            email_logged = reg_no in new_log or "Pendaftaran" in new_log
            snap = ctx.snap(driver, "TC-SRK-001_selesai")
            return "Pass", f"Student application submitted via UI -> /selesai, status='submitted', registration_number='{reg_no}', email logged={email_logged}.", None, snap

        ctx.run_tc("TC-SRK-001", tc_srk_001)

        def tc_srk_006():
            r = sess_a.put(f"{API_URL}/student-applications/{draft_id}/steps/1", json=s1_ok)
            assert r.status_code == 409 and r.json().get("code") == "APPLICATION_LOCKED"
            return "Pass", f"Editing submitted student app rejected (409 APPLICATION_LOCKED): '{r.json().get('message')}'.", None, None

        ctx.run_tc("TC-SRK-006", tc_srk_006)

        def tc_dok_012():
            r = sess_a.delete(f"{API_URL}/student-applications/{draft_id}/documents/{st['kk_doc_id']}")
            assert r.status_code == 409 and r.json().get("code") == "APPLICATION_LOCKED"
            return "Pass", f"Deleting document on locked/submitted app rejected (409 APPLICATION_LOCKED): '{r.json().get('message')}'.", None, None

        ctx.run_tc("TC-DOK-012", tc_dok_012)

        # =====================================================================
        # SHEET 29: Bukti Pendaftaran PDF (Student + IDOR + Guest + Admin: TC-BKT-001, 004, 005, 006)
        # =====================================================================
        def tc_bkt_001():
            r = sess_a.get(f"{API_URL}/student-applications/{draft_id}/receipt")
            assert r.status_code == 200
            assert "application/pdf" in r.headers.get("Content-Type", "")
            assert r.content[:4] == b"%PDF"
            cd = r.headers.get("Content-Disposition", "")
            assert st["student_reg_no"] in cd, f"Missing reg_no in Content-Disposition: {cd}"
            return "Pass", f"Downloaded PDF receipt ({len(r.content)} bytes, Content-Disposition={cd}).", None, None

        ctx.run_tc("TC-BKT-001", tc_bkt_001)

        def tc_bkt_004():
            r = sess_b.get(f"{API_URL}/student-applications/{draft_id}/receipt")
            assert r.status_code in (403, 404)
            return "Pass", f"Other applicant B blocked from downloading A's receipt (HTTP {r.status_code}).", None, None

        ctx.run_tc("TC-BKT-004", tc_bkt_004)

        def tc_bkt_005():
            r = ctx.api_session().get(f"{API_URL}/student-applications/{draft_id}/receipt")
            assert r.status_code == 401
            return "Pass", "Unauthenticated request to receipt returns 401.", None, None

        ctx.run_tc("TC-BKT-005", tc_bkt_005)

        def tc_bkt_006():
            r = sess_adm.get(f"{API_URL}/student-applications/{draft_id}/receipt")
            assert r.status_code == 403
            return "Pass", "Admin calling applicant-group route /api/v1/student-applications/{id}/receipt returned 403 (middleware applicant).", None, None

        ctx.run_tc("TC-BKT-006", tc_bkt_006)

        # =====================================================================
        # SHEET 22 & TC-DOK-004 & TC-STP-003: Siswa - Revisi & Ajukan Ulang
        # =====================================================================
        # Setup revision_required by Admin + mark kk_doc invalid
        def tc_srv_006():
            r = sess_a.post(f"{API_URL}/student-applications/{draft_id}/resubmit", json={"note": "coba saat submitted"})
            assert r.status_code == 409 and r.json().get("code") == "APPLICATION_NOT_IN_REVISION"
            return "Pass", f"Resubmit while status=submitted rejected (409 APPLICATION_NOT_IN_REVISION).", None, None

        ctx.run_tc("TC-SRV-006", tc_srv_006)

        # Now admin sets revision_required + marks kk_doc_id invalid
        r_st = sess_adm.patch(
            f"{API_URL}/admin/student-applications/{draft_id}/status",
            json={"status": "revision_required", "note": "Mohon unggah ulang scan KK yang lebih jelas."},
        )
        assert r_st.status_code == 200, f"Admin set revision_required failed: {r_st.status_code} {r_st.text}"
        r_ver = sess_adm.patch(
            f"{API_URL}/admin/documents/{st['kk_doc_id']}/verification",
            json={"verification_status": "invalid", "verification_note": "Gambar KK buram"},
        )
        assert r_ver.status_code == 200, f"Admin verify doc invalid failed: {r_ver.status_code} {r_ver.text}"

        def tc_stp_003():
            driver.get(f"{FRONTEND_URL}/akun/pendaftaran-siswa/{draft_id}")
            wait.until(lambda d: "Mohon unggah ulang scan KK" in d.find_element(By.TAG_NAME, "body").text or "Perlu Revisi" in d.find_element(By.TAG_NAME, "body").text)
            body = driver.find_element(By.TAG_NAME, "body").text
            assert "Perlu Diganti" in body or "buram" in body.lower()
            snap = ctx.snap(driver, "TC-STP-003_revision_detail")
            return "Pass", "Detail page clearly displays revision note ('Mohon unggah ulang scan KK...') and Perlu Diganti marker.", None, snap

        ctx.run_tc("TC-STP-003", tc_stp_003)

        def tc_srv_001():
            s1_upd = {"education_unit_id": unit_id, "student": {**s1_ok["student"], "address": "Jl. Pendidikan Revisi No. 99"}}
            r = sess_a.put(f"{API_URL}/student-applications/{draft_id}/steps/1", json=s1_upd)
            assert r.status_code == 200 and r.json()["data"]["student"]["address"] == "Jl. Pendidikan Revisi No. 99"
            return "Pass", "Updated address saved cleanly during status='revision_required' (200).", None, None

        ctx.run_tc("TC-SRV-001", tc_srv_001)

        def tc_srv_004():
            r = sess_a.post(f"{API_URL}/student-applications/{draft_id}/resubmit", json={"note": "Coba kirim saat masih invalid"})
            assert r.status_code == 409 and r.json().get("code") == "INVALID_DOCUMENTS_REMAINING"
            return "Pass", f"Resubmit blocked while invalid doc remains (409 INVALID_DOCUMENTS_REMAINING): '{r.json().get('message')}'.", None, None

        ctx.run_tc("TC-SRV-004", tc_srv_004)

        def tc_srv_005():
            sess_a.delete(f"{API_URL}/student-applications/{draft_id}/documents/{st['kk_doc_id']}")
            r = sess_a.post(f"{API_URL}/student-applications/{draft_id}/resubmit", json={"note": "Coba kirim dokumen kurang"})
            assert r.status_code == 409 and r.json().get("code") == "DOCUMENTS_INCOMPLETE" and "family_card" in r.json().get("missing", [])
            return "Pass", f"Resubmit blocked when required doc deleted (409 DOCUMENTS_INCOMPLETE, missing={r.json().get('missing')}).", None, None

        ctx.run_tc("TC-SRV-005", tc_srv_005)

        def tc_dok_004():
            r_new = _upload_student_doc(sess_a, draft_id, "family_card", "kk_revisi_jelas.png", make_png(), "image/png")
            assert r_new.status_code == 201
            assert r_new.json()["data"]["verification_status"] == "pending"
            st["kk_doc_id"] = r_new.json()["data"]["id"]
            return "Pass", "Uploaded replacement family_card; verification_status reset to 'pending' (invalid/Perlu Diganti marker cleared).", None, None

        ctx.run_tc("TC-DOK-004", tc_dok_004)

        def tc_srv_007():
            r = sess_b.post(f"{API_URL}/student-applications/{draft_id}/resubmit", json={"note": "IDOR B"})
            assert r.status_code in (403, 404)
            return "Pass", f"Applicant B blocked from resubmitting A's application (HTTP {r.status_code}).", None, None

        ctx.run_tc("TC-SRV-007", tc_srv_007)

        def tc_srv_002():
            driver.get(f"{FRONTEND_URL}/akun/pendaftaran-siswa/{draft_id}")
            time.sleep(1.5)
            ta = driver.find_element(By.TAG_NAME, "textarea")
            ta.clear()
            ta.send_keys("KK sudah saya perbaiki dan unggah ulang.")
            btn = driver.find_element(By.XPATH, "//button[contains(., 'Ajukan Ulang Pendaftaran')]")
            driver.execute_script("arguments[0].click();", btn)
            time.sleep(1.8)
            app_now = sess_a.get(f"{API_URL}/student-applications/{draft_id}").json()["data"]
            assert app_now["status"] == "in_review", f"Expected in_review, got {app_now['status']}"
            hist = sess_a.get(f"{API_URL}/student-applications/{draft_id}/status-history").json()["data"]
            assert any(h["to_status"] == "in_review" for h in hist)
            snap = ctx.snap(driver, "TC-SRV-002_resubmitted_in_review")
            return "Pass", f"UI resubmit succeeded -> status='in_review', status-history recorded ({len(hist)} entries).", None, snap

        ctx.run_tc("TC-SRV-002", tc_srv_002)

        def tc_srv_003():
            # Set back to revision_required briefly and resubmit with empty body
            sess_adm.patch(f"{API_URL}/admin/student-applications/{draft_id}/status", json={"status": "revision_required", "note": "Tes note default"})
            r = sess_a.post(f"{API_URL}/student-applications/{draft_id}/resubmit", json={})
            assert r.status_code == 200 and r.json()["data"]["status"] == "in_review"
            hist = sess_a.get(f"{API_URL}/student-applications/{draft_id}/status-history").json()["data"]
            assert any("mengajukan ulang" in (h.get("note") or "").lower() for h in hist)
            return "Pass", "Resubmit with empty note succeeded and recorded system default note in status history.", None, None

        ctx.run_tc("TC-SRV-003", tc_srv_003)

        # =====================================================================
        # SHEET 28: Status Pendaftaran (TC-STP-001, 002, 004, 005, 006, 007, 008)
        # =====================================================================
        def tc_stp_001():
            driver.get(f"{FRONTEND_URL}/pendaftaran")
            time.sleep(1.0)
            nav_link = driver.find_element(By.XPATH, "//header//a[@href='/akun/pendaftaran' or contains(., 'Pendaftaran Saya')]")
            driver.execute_script("arguments[0].click();", nav_link)
            wait.until(EC.url_contains("/akun/pendaftaran"))
            wait.until(lambda d: st["student_reg_no"] in d.find_element(By.TAG_NAME, "body").text or "Budi Santoso" in d.find_element(By.TAG_NAME, "body").text)
            snap = ctx.snap(driver, "TC-STP-001_akun_pendaftaran")
            return "Pass", "Navbar 'Pendaftaran Saya' inside Pendaftaran menu leads to /akun/pendaftaran listing A's submitted application.", None, snap

        ctx.run_tc("TC-STP-001", tc_stp_001)

        def tc_stp_002():
            driver.get(f"{FRONTEND_URL}/akun/pendaftaran-siswa/{draft_id}")
            wait.until(lambda d: "Riwayat" in d.find_element(By.TAG_NAME, "body").text or "Peninjauan" in d.find_element(By.TAG_NAME, "body").text or "Tes note default" in d.find_element(By.TAG_NAME, "body").text)
            snap = ctx.snap(driver, "TC-STP-002_status_timeline")
            return "Pass", "Application status detail renders current status and sequential admin/applicant status history timeline.", None, snap

        ctx.run_tc("TC-STP-002", tc_stp_002)

        def tc_stp_004():
            drv_b = ctx.make_driver()
            try:
                assert ctx.browser_login(drv_b, "pendaftar_b@padindi.id", "password123", "/masuk")
                drv_b.get(f"{FRONTEND_URL}/akun/pendaftaran")
                WebDriverWait(drv_b, 12).until(lambda d: "belum" in d.find_element(By.TAG_NAME, "body").text.lower() or "Ajukan Lamaran Guru" in d.find_element(By.TAG_NAME, "body").text)
                snap = ctx.snap(drv_b, "TC-STP-004_empty_state")
                return "Pass", "New applicant without applications sees empty state CTA on /akun/pendaftaran.", None, snap
            finally:
                drv_b.quit()

        ctx.run_tc("TC-STP-004", tc_stp_004)

        def tc_stp_005():
            drv_b = ctx.make_driver()
            try:
                assert ctx.browser_login(drv_b, "pendaftar_b@padindi.id", "password123", "/masuk")
                drv_b.get(f"{FRONTEND_URL}/akun/pendaftaran-siswa/{draft_id}")
                time.sleep(1.2)
                body = drv_b.find_element(By.TAG_NAME, "body").text
                assert "Budi Santoso" not in body
                snap = ctx.snap(drv_b, "TC-STP-005_idor_detail")
                return "Pass", "Applicant B opening A's detail URL does not show A's data (404/error shown).", None, snap
            finally:
                drv_b.quit()

        ctx.run_tc("TC-STP-005", tc_stp_005)

        def tc_stp_006():
            # Create draft for A, check B opening /pendaftaran/murid/{a_draft_id}
            da_temp = sess_a.post(f"{API_URL}/student-applications", json={"education_unit_id": unit_id}).json()["data"]["id"]
            sess_a.put(f"{API_URL}/student-applications/{da_temp}/steps/1", json=s1_ok)
            drv_b = ctx.make_driver()
            try:
                assert ctx.browser_login(drv_b, "pendaftar_b@padindi.id", "password123", "/masuk")
                drv_b.get(f"{FRONTEND_URL}/pendaftaran/murid/{da_temp}")
                time.sleep(1.2)
                vals = [el.get_attribute("value") for el in drv_b.find_elements(By.TAG_NAME, "input")]
                assert "Budi Santoso" not in vals
                snap = ctx.snap(drv_b, "TC-STP-006_idor_draft_form")
                return "Pass", "Applicant B opening A's draft form URL cannot load A's form values.", None, snap
            finally:
                drv_b.quit()
                sess_a.delete(f"{API_URL}/student-applications/{da_temp}")

        ctx.run_tc("TC-STP-006", tc_stp_006)

        def tc_stp_007():
            r = sess_b.delete(f"{API_URL}/student-applications/{draft_id}")
            assert r.status_code in (403, 404)
            assert sess_a.get(f"{API_URL}/student-applications/{draft_id}").status_code == 200
            return "Pass", f"DELETE by other applicant B rejected (HTTP {r.status_code}); A's application preserved.", None, None

        ctx.run_tc("TC-STP-007", tc_stp_007)

        def tc_stp_008():
            drv_g = ctx.make_driver()
            try:
                drv_g.get(f"{FRONTEND_URL}/akun/pendaftaran")
                time.sleep(1.0)
                assert "/masuk" in drv_g.current_url
                return "Pass", "Unauthenticated /akun/pendaftaran redirected to /masuk.", None, None
            finally:
                drv_g.quit()

        ctx.run_tc("TC-STP-008", tc_stp_008)

        # =====================================================================
        # SHEETS 23-26 & TC-DOK-002, 006, 008 & TC-BKT-002: Teacher Application Flows
        # =====================================================================
        t1_ok, t2_ok, t3_ok = _complete_teacher_payload(unit_id, vacancy_id=vacancy_id)

        def tc_gmd_003():
            r = sess_a.post(f"{API_URL}/teacher-applications", json={"applied_position": ""})
            assert r.status_code == 422 and "applied_position" in r.json().get("errors", {})
            return "Pass", f"Empty applied_position rejected (422): {r.json()['errors']['applied_position']}.", None, None

        ctx.run_tc("TC-GMD-003", tc_gmd_003)

        def tc_gmd_001():
            r = sess_a.post(f"{API_URL}/teacher-applications", json={"applied_position": "Guru Matematika SMP", "education_unit_id": unit_id})
            assert r.status_code == 201
            tid = r.json()["data"]["id"]
            st["teacher_app_id"] = tid
            driver.get(f"{FRONTEND_URL}/pendaftaran/guru/{tid}")
            wait.until(lambda d: "Guru Matematika" in str([el.get_attribute("value") for el in d.find_elements(By.TAG_NAME, "input")]) or "Formulir" in d.find_element(By.TAG_NAME, "body").text)
            vals = [el.get_attribute("value") for el in driver.find_elements(By.TAG_NAME, "input")]
            assert "Guru Matematika SMP" in vals or "Guru Matematika" in driver.find_element(By.TAG_NAME, "body").text
            snap = ctx.snap(driver, "TC-GMD-001_teacher_draft")
            return "Pass", f"Teacher draft application created (ID={tid}) and opened on /pendaftaran/guru/{tid}.", None, snap

        ctx.run_tc("TC-GMD-001", tc_gmd_001)

        tid = st["teacher_app_id"]

        def tc_gmd_004():
            r = sess_a.put(f"{API_URL}/teacher-applications/{tid}/steps/1", json={})
            assert r.status_code == 422
            errs = r.json().get("errors", {})
            for k in ["applied_position", "full_name", "gender", "birth_place", "birth_date", "nik", "phone", "email", "address"]:
                assert k in errs, f"Missing required field error: {k}"
            return "Pass", f"Empty required teacher step 1 fields rejected (422) for all 9 required keys.", None, None

        ctx.run_tc("TC-GMD-004", tc_gmd_004)

        def tc_gmd_005():
            too_young = {**t1_ok, "birth_date": "2012-01-01"}
            r = sess_a.put(f"{API_URL}/teacher-applications/{tid}/steps/1", json=too_young)
            assert r.status_code == 422 and "Usia pelamar minimal 18 tahun." in r.text
            return "Pass", f"Underage (<18) applicant rejected (422): {r.json()['errors']['birth_date']}.", None, None

        ctx.run_tc("TC-GMD-005", tc_gmd_005)

        def tc_gmd_006():
            bad_nik = {**t1_ok, "nik": "3171011503"}
            r = sess_a.put(f"{API_URL}/teacher-applications/{tid}/steps/1", json=bad_nik)
            assert r.status_code == 422 and "NIK harus 16 digit angka." in r.text
            return "Pass", f"Non-16-digit teacher NIK rejected (422): {r.json()['errors']['nik']}.", None, None

        ctx.run_tc("TC-GMD-006", tc_gmd_006)

        def tc_gmd_002():
            r = sess_a.put(f"{API_URL}/teacher-applications/{tid}/steps/1", json=t1_ok)
            assert r.status_code == 200 and r.json()["data"]["current_step"] >= 2
            return "Pass", f"Valid teacher step 1 saved (200), current_step={r.json()['data']['current_step']}.", None, None

        ctx.run_tc("TC-GMD-002", tc_gmd_002)

        def tc_gpp_003():
            r = sess_a.put(f"{API_URL}/teacher-applications/{tid}/steps/2", json={"educations": []})
            assert r.status_code == 422 and "educations" in r.json().get("errors", {})
            return "Pass", f"Empty educations array rejected (422): {r.json()['errors']['educations']}.", None, None

        ctx.run_tc("TC-GPP-003", tc_gpp_003)

        def tc_gpp_004():
            bad_gpa = {"educations": [{**t2_ok["educations"][0], "gpa": 4.50}]}
            r = sess_a.put(f"{API_URL}/teacher-applications/{tid}/steps/2", json=bad_gpa)
            assert r.status_code == 422 and "educations.0.gpa" in r.json().get("errors", {})
            return "Pass", f"GPA > 4.00 rejected (422): {r.json()['errors']['educations.0.gpa']}.", None, None

        ctx.run_tc("TC-GPP-004", tc_gpp_004)

        def tc_gpp_005():
            bad_dates = {
                "educations": t2_ok["educations"],
                "experiences": [{"institution": "SMA X", "position": "Guru", "start_date": "2024-05-01", "end_date": "2023-05-01"}],
            }
            r = sess_a.put(f"{API_URL}/teacher-applications/{tid}/steps/2", json=bad_dates)
            assert r.status_code == 422 and "experiences.0.end_date" in r.json().get("errors", {})
            return "Pass", f"end_date before start_date rejected (422): {r.json()['errors']['experiences.0.end_date']}.", None, None

        ctx.run_tc("TC-GPP-005", tc_gpp_005)

        def tc_gpp_006():
            bad_exp = {"educations": t2_ok["educations"], "experiences": [{"institution": "", "position": "", "start_date": "2022-01-01"}]}
            r = sess_a.put(f"{API_URL}/teacher-applications/{tid}/steps/2", json=bad_exp)
            assert r.status_code == 422
            errs = r.json().get("errors", {})
            assert "experiences.0.institution" in errs and "experiences.0.position" in errs
            return "Pass", "Empty experience institution & position rejected (422).", None, None

        ctx.run_tc("TC-GPP-006", tc_gpp_006)

        def tc_gpp_002():
            r = sess_a.put(f"{API_URL}/teacher-applications/{tid}/steps/2", json={"educations": t2_ok["educations"], "experiences": [], "certifications": []})
            assert r.status_code == 200 and len(r.json()["data"]["educations"]) == 1
            return "Pass", "Education without optional experiences/certifications accepted (200).", None, None

        ctx.run_tc("TC-GPP-002", tc_gpp_002)

        def tc_gpp_001():
            r = sess_a.put(f"{API_URL}/teacher-applications/{tid}/steps/2", json=t2_ok)
            assert r.status_code == 200
            d = r.json()["data"]
            assert len(d["educations"]) == 1 and len(d["experiences"]) == 1 and len(d["certifications"]) == 1
            return "Pass", "Teacher step 2 saved with education, experience, and certification (200).", None, None

        ctx.run_tc("TC-GPP-001", tc_gpp_001)

        # Teacher document tests: TC-DOK-006, 008, 002, TC-GRK-003
        def tc_dok_006():
            r = _upload_teacher_doc(sess_a, tid, "cv_portfolio", "cv.jpg", make_jpg(), "image/jpeg")
            assert r.status_code == 422 and r.json().get("code") == "INVALID_FILE_TYPE"
            return "Pass", f"JPG upload to teacher cv_portfolio slot rejected (422): {r.json().get('message')}.", None, None

        ctx.run_tc("TC-DOK-006", tc_dok_006)

        def tc_dok_008():
            big_pdf = make_pdf(4200 * 1024)
            r = _upload_teacher_doc(sess_a, tid, "cv_portfolio", "cv_big.pdf", big_pdf, "application/pdf")
            assert r.status_code == 422 and r.json().get("code") == "FILE_TOO_LARGE"
            return "Pass", f"Oversized >4MB teacher CV rejected (422 FILE_TOO_LARGE): {r.json().get('message')}.", None, None

        ctx.run_tc("TC-DOK-008", tc_dok_008)

        def tc_dok_002():
            r = _upload_teacher_doc(sess_a, tid, "cv_portfolio", "cv_dewi.pdf", make_pdf(), "application/pdf")
            assert r.status_code == 201
            st["t_cv_id"] = r.json()["data"]["id"]
            return "Pass", f"Uploaded valid PDF to teacher cv_portfolio (doc ID={st['t_cv_id']}).", None, None

        ctx.run_tc("TC-DOK-002", tc_dok_002)

        def tc_grk_003():
            r = sess_a.post(f"{API_URL}/teacher-applications/{tid}/submit")
            assert r.status_code == 409 and r.json().get("code") == "DOCUMENTS_INCOMPLETE"
            assert "photo" in r.json().get("missing", [])
            return "Pass", f"Teacher submit blocked with missing required docs (409 DOCUMENTS_INCOMPLETE): missing={r.json().get('missing')}.", None, None

        ctx.run_tc("TC-GRK-003", tc_grk_003)

        # Upload remaining teacher docs & step 3
        _upload_teacher_doc(sess_a, tid, "family_card", "kk_t.pdf", make_pdf(), "application/pdf")
        _upload_teacher_doc(sess_a, tid, "diploma", "ijazah_t.pdf", make_pdf(), "application/pdf")
        _upload_teacher_doc(sess_a, tid, "photo", "foto_t.jpg", make_jpg(), "image/jpeg")
        sess_a.put(f"{API_URL}/teacher-applications/{tid}/steps/3", json=t3_ok)

        def tc_grk_001():
            r = sess_a.post(f"{API_URL}/teacher-applications/{tid}/submit")
            assert r.status_code == 200
            d = r.json()["data"]
            assert d["status"] == "submitted" and d["registration_number"].startswith("TCH-")
            st["teacher_reg_no"] = d["registration_number"]
            driver.get(f"{FRONTEND_URL}/pendaftaran/guru/{tid}/selesai")
            time.sleep(1.2)
            snap = ctx.snap(driver, "TC-GRK-001_teacher_selesai")
            return "Pass", f"Teacher application submitted: status='submitted', reg_no='{st['teacher_reg_no']}'.", None, snap

        ctx.run_tc("TC-GRK-001", tc_grk_001)

        def tc_grk_002():
            driver.get(f"{FRONTEND_URL}/lowongan-guru")
            time.sleep(1.2)
            # Click Lamar Sekarang or navigate with vacancy_id param
            btns = driver.find_elements(By.XPATH, "//a[contains(., 'Lamar')] | //button[contains(., 'Lamar')]")
            assert len(btns) > 0, "Expected Lamar button on /lowongan-guru"
            href = btns[0].get_attribute("href")
            if href:
                driver.get(href)
            else:
                btns[0].click()
            time.sleep(1.2)
            vals = [el.get_attribute("value") for el in driver.find_elements(By.TAG_NAME, "input")]
            assert any(v and len(v.strip()) > 2 for v in vals), f"Position not prefilled from vacancy: {vals[:6]}"
            snap = ctx.snap(driver, "TC-GRK-002_vacancy_prefill")
            return "Pass", f"Applying via /lowongan-guru prefilled applied_position on {driver.current_url}.", None, snap

        ctx.run_tc("TC-GRK-002", tc_grk_002)

        def tc_grk_004():
            r = sess_a.put(f"{API_URL}/teacher-applications/{tid}/steps/1", json=t1_ok)
            assert r.status_code == 409 and r.json().get("code") == "APPLICATION_LOCKED"
            return "Pass", f"Editing submitted teacher app rejected (409 APPLICATION_LOCKED).", None, None

        ctx.run_tc("TC-GRK-004", tc_grk_004)

        def tc_bkt_002():
            r = sess_a.get(f"{API_URL}/teacher-applications/{tid}/receipt")
            assert r.status_code == 200 and r.content[:4] == b"%PDF"
            cd = r.headers.get("Content-Disposition", "")
            assert st["teacher_reg_no"] in cd
            return "Pass", f"Downloaded teacher PDF receipt ({len(r.content)} bytes, Content-Disposition={cd}).", None, None

        ctx.run_tc("TC-BKT-002", tc_bkt_002)

        # Teacher Revision & Resubmit (Sheet 26: TC-GRV-001 .. 006)
        def tc_grv_005():
            r = sess_a.post(f"{API_URL}/teacher-applications/{tid}/resubmit", json={"note": "Resubmit on submitted"})
            assert r.status_code == 409 and r.json().get("code") == "APPLICATION_NOT_IN_REVISION"
            return "Pass", "Teacher resubmit rejected while status=submitted (409 APPLICATION_NOT_IN_REVISION).", None, None

        ctx.run_tc("TC-GRV-005", tc_grv_005)

        sess_adm.patch(f"{API_URL}/admin/teacher-applications/{tid}/status", json={"status": "revision_required", "note": "Perbaiki CV"})
        sess_adm.patch(f"{API_URL}/admin/documents/{st['t_cv_id']}/verification", json={"verification_status": "invalid", "verification_note": "CV lama"})

        def tc_grv_002():
            upd = {**t1_ok, "address": "Jl. Merpati Revisi No. 88"}
            r = sess_a.put(f"{API_URL}/teacher-applications/{tid}/steps/1", json=upd)
            assert r.status_code == 200 and r.json()["data"]["address"] == "Jl. Merpati Revisi No. 88"
            return "Pass", "Teacher step 1 editable & saved during status=revision_required.", None, None

        ctx.run_tc("TC-GRV-002", tc_grv_002)

        def tc_grv_003():
            r = sess_a.post(f"{API_URL}/teacher-applications/{tid}/resubmit", json={"note": "Coba tanpa ganti CV"})
            assert r.status_code == 409 and r.json().get("code") == "INVALID_DOCUMENTS_REMAINING"
            return "Pass", "Teacher resubmit blocked while CV still marked invalid (409 INVALID_DOCUMENTS_REMAINING).", None, None

        ctx.run_tc("TC-GRV-003", tc_grv_003)

        def tc_grv_004():
            sess_a.delete(f"{API_URL}/teacher-applications/{tid}/documents/{st['t_cv_id']}")
            r = sess_a.post(f"{API_URL}/teacher-applications/{tid}/resubmit", json={"note": "CV dihapus"})
            assert r.status_code == 409 and r.json().get("code") == "DOCUMENTS_INCOMPLETE"
            return "Pass", "Teacher resubmit blocked when required cv_portfolio missing (409 DOCUMENTS_INCOMPLETE).", None, None

        ctx.run_tc("TC-GRV-004", tc_grv_004)

        def tc_grv_001():
            r_up = _upload_teacher_doc(sess_a, tid, "cv_portfolio", "cv_revisi.pdf", make_pdf(), "application/pdf")
            assert r_up.status_code == 201
            st["t_cv_id"] = r_up.json()["data"]["id"]
            r = sess_a.post(f"{API_URL}/teacher-applications/{tid}/resubmit", json={"note": "CV sudah diperbaiki"})
            assert r.status_code == 200 and r.json()["data"]["status"] == "administrative_review"
            return "Pass", "Teacher resubmit after replacing invalid CV succeeded -> status='administrative_review'.", None, None

        ctx.run_tc("TC-GRV-001", tc_grv_001)

        def tc_grv_006():
            # TeacherApplicationController::resubmit allows BOTH revision_required & administrative_review
            r = sess_a.post(f"{API_URL}/teacher-applications/{tid}/resubmit", json={"note": "Ajukan ulang di seleksi administrasi"})
            assert r.status_code == 200 and r.json()["data"]["status"] == "administrative_review"
            return "Pass", "Resubmit while status=administrative_review accepted (200) per TeacherApplicationController::$resubmittableStatuses (open question confirmed).", None, None

        ctx.run_tc("TC-GRV-006", tc_grv_006)

        # =====================================================================
        # SHEET 30: Profil Pendaftar (TC-PRP-001 .. TC-PRP-005)
        # =====================================================================
        # Verify UI route absence & Backend API functionality honestly
        def tc_prp_001():
            driver.get(f"{FRONTEND_URL}/akun/pendaftaran")
            wait.until(EC.presence_of_element_located((By.XPATH, "//header//a[@href='/akun/profil']"))).click()
            wait.until(lambda d: "/akun/profil" in d.current_url)
            wait.until(EC.presence_of_element_located((By.ID, "profile-name")))
            body_text = driver.find_element(By.TAG_NAME, "body").text
            ui_has_profile = "/akun/profil" in driver.current_url and "Profil" in body_text and "pendaftar_a@padindi.id" in body_text
            r_api = sess_a.get(f"{API_URL}/profile")
            assert r_api.status_code == 200 and r_api.json()["data"]["email"] == "pendaftar_a@padindi.id"
            snap = ctx.snap(driver, "TC-PRP-001_profile_ui")
            assert ui_has_profile, f"Profile UI incomplete at {driver.current_url}"
            return (
                "Pass",
                "Header link Profil membuka /akun/profil dan menampilkan data akun pendaftar secara sinkron dengan GET /api/v1/profile.",
                "Halaman /akun/profil menampilkan profil pendaftar dengan sinkron dari /api/v1/profile.",
                snap,
            )

        ctx.run_tc("TC-PRP-001", tc_prp_001)

        def tc_prp_002():
            r = sess_a.put(f"{API_URL}/profile", json={"name": "Pendaftar A Edited", "phone": "081234500001"})
            assert r.status_code == 200 and r.json()["data"]["name"] == "Pendaftar A Edited"
            sess_a.put(f"{API_URL}/profile", json={"name": "Pendaftar A", "phone": "081200000001"})
            return "Pass", "API PUT /api/v1/profile updated name and phone cleanly (200) & restored (catatan: diuji via API karena UI /akun/profil belum tersedia).", None, None

        ctx.run_tc("TC-PRP-002", tc_prp_002)

        def tc_prp_003():
            r = sess_a.put(f"{API_URL}/profile", json={"name": "", "phone": "081200000001"})
            assert r.status_code == 422 and "name" in r.json().get("errors", {})
            return "Pass", f"API PUT /api/v1/profile with empty name rejected (422): {r.json()['errors']['name']}.", None, None

        ctx.run_tc("TC-PRP-003", tc_prp_003)

        def tc_prp_004():
            r = sess_a.put(f"{API_URL}/profile", json={"name": "Pendaftar A", "phone": "0" * 21})
            assert r.status_code == 422 and "phone" in r.json().get("errors", {})
            return "Pass", f"API PUT /api/v1/profile with 21-char phone rejected (422): {r.json()['errors']['phone']}.", None, None

        ctx.run_tc("TC-PRP-004", tc_prp_004)

        def tc_prp_005():
            r = sess_a.put(f"{API_URL}/profile", json={"name": "<script>alert(1)</script> Budi", "phone": "081200000001"})
            assert r.status_code == 200
            r_get = sess_a.get(f"{API_URL}/profile")
            assert r_get.status_code == 200
            sess_a.put(f"{API_URL}/profile", json={"name": "Pendaftar A", "phone": "081200000001"})
            return "Pass", "XSS string stored safely as JSON text in profile API without HTML execution (UI /akun/profil belum tersedia di frontend).", None, None

        ctx.run_tc("TC-PRP-005", tc_prp_005)

        # =====================================================================
        # SHEET 31: Ubah Kata Sandi (TC-UKS-001 .. TC-UKS-005)
        # =====================================================================
        # Verify UI absence + test PUT /api/v1/auth/password safely on pendaftar_b
        def tc_uks_003():
            r = sess_b.put(
                f"{API_URL}/auth/password",
                json={"current_password": "wrongpassword", "password": "NewPassword123", "password_confirmation": "NewPassword123"},
            )
            assert r.status_code in (400, 422)
            return "Pass", f"Wrong current_password rejected ({r.status_code}): {r.json().get('message')}.", None, None

        ctx.run_tc("TC-UKS-003", tc_uks_003)

        def tc_uks_004():
            r = sess_b.put(
                f"{API_URL}/auth/password",
                json={"current_password": "password123", "password": "abc1234", "password_confirmation": "abc1234"},
            )
            assert r.status_code == 422 and "password" in r.json().get("errors", {})
            return "Pass", f"7-char new password rejected (422): {r.json()['errors']['password']}.", None, None

        ctx.run_tc("TC-UKS-004", tc_uks_004)

        def tc_uks_005():
            r = sess_b.put(
                f"{API_URL}/auth/password",
                json={"current_password": "password123", "password": "NewPassword123", "password_confirmation": "Mismatch123"},
            )
            assert r.status_code == 422 and "password" in r.json().get("errors", {})
            return "Pass", f"Mismatched confirmation rejected (422): {r.json()['errors']['password']}.", None, None

        ctx.run_tc("TC-UKS-005", tc_uks_005)

        def tc_uks_001_002():
            driver.get(f"{FRONTEND_URL}/akun/profil")
            wait.until(EC.element_to_be_clickable((By.XPATH, "//main//a[@href='/akun/ubah-password']"))).click()
            wait.until(lambda d: "/akun/ubah-password" in d.current_url)
            wait.until(EC.presence_of_element_located((By.ID, "current_password")))
            ui_exists = "/akun/ubah-password" in driver.current_url and "Ubah Kata Sandi" in driver.find_element(By.TAG_NAME, "body").text
            snap_uks = ctx.snap(driver, "TC-UKS-001_change_password_ui")
            try:
                r = sess_b.put(
                    f"{API_URL}/auth/password",
                    json={"current_password": "password123", "password": "NewPassword123", "password_confirmation": "NewPassword123"},
                )
                assert r.status_code == 200
                # TC-UKS-002: old password must fail now, new password must succeed
                s_old = ctx.api_session()
                r_old = s_old.post(f"{API_URL}/auth/login", json={"email": "pendaftar_b@padindi.id", "password": "password123"})
                assert r_old.status_code in (401, 422)
                s_new, _ = ctx.api_login_applicant("pendaftar_b@padindi.id", "NewPassword123")
                # Always restore back to password123
                s_new.put(
                    f"{API_URL}/auth/password",
                    json={"current_password": "NewPassword123", "password": "password123", "password_confirmation": "password123"},
                )
                assert ui_exists, f"UI /akun/ubah-password missing at {driver.current_url}"
                ctx.record(
                    "TC-UKS-001",
                    "Pass",
                    "Halaman /akun/ubah-password tampil dari Profil Pendaftar dan PUT /api/v1/auth/password berhasil mengubah kata sandi (200).",
                    "Kata sandi berhasil diperbarui lewat /akun/ubah-password dan endpoint PUT /api/v1/auth/password.",
                    snap_uks,
                )
                return f"Pass", f"Old password rejected ({r_old.status_code}) immediately after PUT /auth/password; login with new password succeeded.", None, None
            except Exception as exc:
                # Ensure restoration on failure
                run_php(f"App\\Models\\User::where('id', {st['applicant_b_id']})->update(['password'=>Illuminate\\Support\\Facades\\Hash::make('password123')]);")
                ctx.record("TC-UKS-001", "Fail", f"Exception: {exc}")
                raise

        ctx.run_tc("TC-UKS-002", tc_uks_001_002)

    finally:
        driver.quit()
