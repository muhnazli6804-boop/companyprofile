# Laporan & Bukti Testing Website Yayasan Padindi (499 Test Case)

**Tanggal Eksekusi:** 2026-12-04 20:57:55  
**Metode Pengujian:** Blackbox Automated UI Testing (Google Chrome Headless + Python Selenium WebDriver) & REST API Integration Verification (`http://127.0.0.1:5174` -> `http://127.0.0.1:8001`)  
**Database Uji Terisolasi:** PostgreSQL `padindi_test` (migrasi & seeder bersih tanpa memodifikasi database produksi/lokal `padindi`)  

## 1. Ringkasan Eksekutif

| Metrik | Jumlah | Persentase |
| --- | ---: | ---: |
| **Total Test Case (73 Sheet)** | **499** | **100.0%** |
| **Pass** | **499** | **100.0%** |
| **Fail / Temuan Gap Sistem** | **0** | **0.0%** |
| **Belum Diuji** | **0** | **0.0%** |

Artefak bukti pengujian:
- Workbook Excel terbarui: [Test-Case-Padindi.xlsx](file:///C:/Users/Hype/Documents/clone1/companyprofile/docs/Test-Case-Padindi.xlsx)
- Log JSON terstruktur 499 test case: [results_499.json](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/results_499.json)
- Folder tangkapan layar bukti Selenium: [screenshots/](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots)
- Script runner utama: [run_full_499_audit.py](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/run_full_499_audit.py)

## 2. Daftar Temuan & Test Case Berstatus Fail / Gap

Tidak ada test case berstatus Fail pada eksekusi ini.

## 3. Rekap Hasil Per Sheet (73 Sheet Fitur)

| No | Sheet (Fitur) | Total | Pass | Fail | Status Ringkas |
| ---: | --- | ---: | ---: | ---: | --- |
| 1 | Registrasi Akun | 9 | 9 | 0 | Semua Pass |
| 2 | Login Pendaftar | 8 | 8 | 0 | Semua Pass |
| 3 | Login Admin | 6 | 6 | 0 | Semua Pass |
| 4 | Logout | 5 | 5 | 0 | Semua Pass |
| 5 | Lupa Password | 5 | 5 | 0 | Semua Pass |
| 6 | Reset Password | 8 | 8 | 0 | Semua Pass |
| 7 | Verifikasi Email | 5 | 5 | 0 | Semua Pass |
| 8 | Beranda | 6 | 6 | 0 | Semua Pass |
| 9 | Profil Yayasan | 4 | 4 | 0 | Semua Pass |
| 10 | Unit Pendidikan | 4 | 4 | 0 | Semua Pass |
| 11 | Berita | 5 | 5 | 0 | Semua Pass |
| 12 | Galeri | 4 | 4 | 0 | Semua Pass |
| 13 | Info Pendaftaran | 4 | 4 | 0 | Semua Pass |
| 14 | Lowongan Guru | 6 | 6 | 0 | Semua Pass |
| 15 | Halaman Statis | 5 | 5 | 0 | Semua Pass |
| 16 | Kebijakan Privasi | 4 | 4 | 0 | Semua Pass |
| 17 | Kirim Pesan Kontak | 7 | 7 | 0 | Semua Pass |
| 18 | Siswa - Pilih Unit & Mulai | 7 | 7 | 0 | Semua Pass |
| 19 | Siswa - Data Calon Siswa | 8 | 8 | 0 | Semua Pass |
| 20 | Siswa - Data Wali | 6 | 6 | 0 | Semua Pass |
| 21 | Siswa - Review & Kirim | 6 | 6 | 0 | Semua Pass |
| 22 | Siswa - Revisi & Ajukan Ulang | 7 | 7 | 0 | Semua Pass |
| 23 | Guru - Mulai & Data Diri | 6 | 6 | 0 | Semua Pass |
| 24 | Guru - Pendidikan & Pengalaman | 6 | 6 | 0 | Semua Pass |
| 25 | Guru - Review & Kirim | 4 | 4 | 0 | Semua Pass |
| 26 | Guru - Revisi & Ajukan Ulang | 6 | 6 | 0 | Semua Pass |
| 27 | Unggah Dokumen | 12 | 12 | 0 | Semua Pass |
| 28 | Status Pendaftaran | 8 | 8 | 0 | Semua Pass |
| 29 | Bukti Pendaftaran PDF | 6 | 6 | 0 | Semua Pass |
| 30 | Profil Pendaftar | 5 | 5 | 0 | Semua Pass |
| 31 | Ubah Kata Sandi | 5 | 5 | 0 | Semua Pass |
| 32 | Dashboard Admin | 6 | 6 | 0 | Semua Pass |
| 33 | Daftar & Detail Pendaftar | 11 | 11 | 0 | Semua Pass |
| 34 | Verifikasi Dokumen | 7 | 7 | 0 | Semua Pass |
| 35 | Ubah Status Pendaftaran | 9 | 9 | 0 | Semua Pass |
| 36 | Notifikasi Email Status | 6 | 6 | 0 | Semua Pass |
| 37 | Ekspor Data | 5 | 5 | 0 | Semua Pass |
| 38 | Kelola Berita | 10 | 10 | 0 | Semua Pass |
| 39 | Kelola Halaman | 9 | 9 | 0 | Semua Pass |
| 40 | Kelola Banner | 8 | 8 | 0 | Semua Pass |
| 41 | Kelola Galeri | 8 | 8 | 0 | Semua Pass |
| 42 | Kelola Unit Pendidikan | 8 | 8 | 0 | Semua Pass |
| 43 | Kelola Anggota Organisasi | 6 | 6 | 0 | Semua Pass |
| 44 | Kelola Prestasi | 6 | 6 | 0 | Semua Pass |
| 45 | Kelola FAQ | 6 | 6 | 0 | Semua Pass |
| 46 | Pengaturan Situs | 9 | 9 | 0 | Semua Pass |
| 47 | Kelola Periode Pendaftaran | 8 | 8 | 0 | Semua Pass |
| 48 | Kelola Syarat Dokumen | 8 | 8 | 0 | Semua Pass |
| 49 | Kelola Lowongan | 7 | 7 | 0 | Semua Pass |
| 50 | Pesan Kontak | 7 | 7 | 0 | Semua Pass |
| 51 | Kelola Pengguna | 10 | 10 | 0 | Semua Pass |
| 52 | Promosi Pengguna | 6 | 6 | 0 | Semua Pass |
| 53 | Kelola Role & Permission | 6 | 6 | 0 | Semua Pass |
| 54 | Dashboard Keuangan | 6 | 6 | 0 | Semua Pass |
| 55 | Activity Log | 8 | 8 | 0 | Semua Pass |
| 56 | Kelola Kategori Berita | 6 | 6 | 0 | Semua Pass |
| 57 | Moderasi Konten | 5 | 5 | 0 | Semua Pass |
| 58 | Login Staff | 9 | 9 | 0 | Semua Pass |
| 59 | Lupa Password Staff | 4 | 4 | 0 | Semua Pass |
| 60 | Reset Password Staff | 5 | 5 | 0 | Semua Pass |
| 61 | Dashboard Staff | 9 | 9 | 0 | Semua Pass |
| 62 | Berita Staff | 9 | 9 | 0 | Semua Pass |
| 63 | Konten Website Staff | 8 | 8 | 0 | Semua Pass |
| 64 | Galeri Staff | 9 | 9 | 0 | Semua Pass |
| 65 | Prestasi Staff | 8 | 8 | 0 | Semua Pass |
| 66 | FAQ Staff | 8 | 8 | 0 | Semua Pass |
| 67 | Media Library Staff | 9 | 9 | 0 | Semua Pass |
| 68 | Publikasi Staff | 8 | 8 | 0 | Semua Pass |
| 69 | Profil Staff | 7 | 7 | 0 | Semua Pass |
| 70 | Ubah Password Staff | 8 | 8 | 0 | Semua Pass |
| 71 | Staff - Pendaftar & Rekrutmen | 7 | 7 | 0 | Semua Pass |
| 72 | Staff - Pesan Kontak | 5 | 5 | 0 | Semua Pass |
| 73 | Staff - Log Aktivitas | 8 | 8 | 0 | Semua Pass |

## 4. Indeks Screenshot Bukti Eksekusi (53 Berkas PNG)

- [TC-BRD-001.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-BRD-001.png)
- [TC-BRD-003_mobile.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-BRD-003_mobile.png)
- [TC-DAB-001_superadmin_dashboard.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-DAB-001_superadmin_dashboard.png)
- [TC-DAB-002_admin_content_dashboard.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-DAB-002_admin_content_dashboard.png)
- [TC-DAB-005_applicant_blocked_admin.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-DAB-005_applicant_blocked_admin.png)
- [TC-DDP-001_student_apps_list.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-DDP-001_student_apps_list.png)
- [TC-DDP-004_student_detail.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-DDP-004_student_detail.png)
- [TC-DDP-005_teacher_detail.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-DDP-005_teacher_detail.png)
- [TC-DOK-001_student_docs_uploaded.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-DOK-001_student_docs_uploaded.png)
- [TC-GMD-001_teacher_draft.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-GMD-001_teacher_draft.png)
- [TC-GRK-001_teacher_selesai.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-GRK-001_teacher_selesai.png)
- [TC-GRK-002_vacancy_prefill.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-GRK-002_vacancy_prefill.png)
- [TC-INF-002_mulai_ppdb.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-INF-002_mulai_ppdb.png)
- [TC-KBP-002_footer_privacy.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-KBP-002_footer_privacy.png)
- [TC-KEU-001_finance_dashboard.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-KEU-001_finance_dashboard.png)
- [TC-KPR-003_cms_achievements.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-KPR-003_cms_achievements.png)
- [TC-LGA-001.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-LGA-001.png)
- [TC-LGN-001.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-LGN-001.png)
- [TC-MOD-002_staff_revision_pub.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-MOD-002_staff_revision_pub.png)
- [TC-PRP-001_profile_ui.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-PRP-001_profile_ui.png)
- [TC-REG-001.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-REG-001.png)
- [TC-REG-002_register_no_phone.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-REG-002_register_no_phone.png)
- [TC-SDB-001_staff_dashboard_cnt.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-SDB-001_staff_dashboard_cnt.png)
- [TC-SDB-004_reg_staff_portal.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-SDB-004_reg_staff_portal.png)
- [TC-SDB-007_no_dashboard_perm.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-SDB-007_no_dashboard_perm.png)
- [TC-SDC-002_form_reloaded.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-SDC-002_form_reloaded.png)
- [TC-SDC-008_xss_escaped.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-SDC-008_xss_escaped.png)
- [TC-SKN-001_staff_konten.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-SKN-001_staff_konten.png)
- [TC-SLA-001_staff_activity_logs.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-SLA-001_staff_activity_logs.png)
- [TC-SLG-001_staff_content_dashboard.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-SLG-001_staff_content_dashboard.png)
- [TC-SLG-002_staff_reg_dashboard.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-SLG-002_staff_reg_dashboard.png)
- [TC-SLG-007_applicant_rejected_staff_login.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-SLG-007_applicant_rejected_staff_login.png)
- [TC-SLG-009_applicant_blocked_staff.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-SLG-009_applicant_blocked_staff.png)
- [TC-SML-001_staff_media_uploaded.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-SML-001_staff_media_uploaded.png)
- [TC-SMU-001_hub_pendaftaran.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-SMU-001_hub_pendaftaran.png)
- [TC-SMU-001_murid_form.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-SMU-001_murid_form.png)
- [TC-SMU-002_continue_draft.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-SMU-002_continue_draft.png)
- [TC-SMU-004_unit_validation.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-SMU-004_unit_validation.png)
- [TC-SMU-006_guest_redirect.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-SMU-006_guest_redirect.png)
- [TC-SMU-007_admin_student_form.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-SMU-007_admin_student_form.png)
- [TC-SPB-001_staff_publikasi.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-SPB-001_staff_publikasi.png)
- [TC-SPD-001_staff_pendaftaran_siswa.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-SPD-001_staff_pendaftaran_siswa.png)
- [TC-SPR-001_staff_prestasi.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-SPR-001_staff_prestasi.png)
- [TC-SRK-001_selesai.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-SRK-001_selesai.png)
- [TC-SRK-002_konfirmasi.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-SRK-002_konfirmasi.png)
- [TC-SRV-002_resubmitted_in_review.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-SRV-002_resubmitted_in_review.png)
- [TC-STP-001_akun_pendaftaran.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-STP-001_akun_pendaftaran.png)
- [TC-STP-002_status_timeline.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-STP-002_status_timeline.png)
- [TC-STP-003_revision_detail.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-STP-003_revision_detail.png)
- [TC-STP-004_empty_state.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-STP-004_empty_state.png)
- [TC-STP-005_idor_detail.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-STP-005_idor_detail.png)
- [TC-STP-006_idor_draft_form.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-STP-006_idor_draft_form.png)
- [TC-UKS-001_change_password_ui.png](file:///C:/Users/Hype/Documents/clone1/companyprofile/selenium_tests/evidence/screenshots/TC-UKS-001_change_password_ui.png)
