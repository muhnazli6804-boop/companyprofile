import time
import uuid
import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

class TestAuthentication:
    """
    Automated test cases untuk modul autentikasi berdasarkan Test-Case-Padindi.xlsx
    Sheets: Registrasi Akun, Login Pendaftar, Login Admin, Logout, Lupa Password, Reset Password, Verifikasi Email, Login Staff
    """

    def test_tc_reg_001_register_page_render(self, driver, base_url):
        """TC-REG-001: Halaman Registrasi Akun Pendaftar (/daftar-akun)"""
        driver.get(f"{base_url}/daftar-akun")
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.XPATH, "//*[contains(text(), 'Daftar') or contains(text(), 'Registrasi')]"))
        )
        assert driver.find_element(By.CSS_SELECTOR, "input[name='name'], input#name") is not None
        assert driver.find_element(By.CSS_SELECTOR, "input[name='email'], input#email") is not None
        assert driver.find_element(By.CSS_SELECTOR, "input[name='password'], input#password") is not None

    def test_tc_reg_002_register_validation_empty(self, driver, base_url):
        """TC-REG-002: Validasi formulir pendaftaran saat dikirim kosong"""
        driver.get(f"{base_url}/daftar-akun")
        submit_btn = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, "button[type='submit']"))
        )
        submit_btn.click()
        time.sleep(1)
        assert "/daftar-akun" in driver.current_url

    def test_tc_lgn_001_applicant_login_navbar_and_logout(self, driver, base_url):
        """TC-LGN-001 & TC-LGO-001: Pendaftar login, navbar tetap sejajar 1 baris dengan Pendaftaran Saya di menu Pendaftaran, lalu Keluar"""
        unique_email = f"selenium_lgn_{uuid.uuid4().hex[:8]}@padindi.id"

        # Daftar akun pendaftar baru terlebih dahulu lalu lanjutkan ke /pendaftaran
        driver.get(f"{base_url}/daftar-akun")
        WebDriverWait(driver, 10).until(
            EC.visibility_of_element_located((By.CSS_SELECTOR, "input#name"))
        ).send_keys("Pendaftar Uji Navbar")
        driver.find_element(By.CSS_SELECTOR, "input#email").send_keys(unique_email)
        driver.find_element(By.CSS_SELECTOR, "input#phone").send_keys("081234567890")
        driver.find_element(By.CSS_SELECTOR, "input#password").send_keys("password123")
        driver.find_element(By.CSS_SELECTOR, "input#password_confirmation").send_keys("password123")
        driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()

        lanjut_btn = WebDriverWait(driver, 12).until(
            EC.element_to_be_clickable((By.XPATH, "//button[contains(., 'Lanjutkan')]"))
        )
        lanjut_btn.click()
        WebDriverWait(driver, 10).until(lambda d: "/pendaftaran" in d.current_url)

        # Pastikan tombol Keluar tampil di navbar, Pendaftaran Saya di submenu Pendaftaran & halaman /pendaftaran
        logout_btn = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.XPATH, "//header//button[@title='Keluar dari akun']"))
        )
        assert "Keluar" in logout_btn.text
        # Brand navbar tetap satu baris (tinggi <= 48px)
        brand_link = driver.find_element(By.CSS_SELECTOR, "header nav > a")
        assert brand_link.size["height"] <= 48

        # Cek tautan Pendaftaran Saya di dalam submenu Pendaftaran dan kartu di /pendaftaran
        submenu_links = driver.find_elements(By.XPATH, "//header//a[@href='/akun/pendaftaran']")
        assert len(submenu_links) >= 1
        assert len(driver.find_elements(By.XPATH, "//main//a[@href='/akun/pendaftaran']")) >= 1

        # Klik Keluar dan verifikasi logout bersih tanpa token tersisa
        driver.execute_script("arguments[0].click();", logout_btn)
        WebDriverWait(driver, 10).until(
            lambda d: d.current_url.rstrip("/") == base_url.rstrip("/")
        )
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.XPATH, "//header//a[@href='/masuk']"))
        )
        assert driver.execute_script("return localStorage.getItem('auth_token');") is None

        # TC-LGN-001: Login kembali lewat /masuk dengan akun yang baru dibuat
        driver.get(f"{base_url}/masuk")
        WebDriverWait(driver, 10).until(
            EC.visibility_of_element_located((By.CSS_SELECTOR, "input#email"))
        ).send_keys(unique_email)
        driver.find_element(By.CSS_SELECTOR, "input#password").send_keys("password123")
        driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
        WebDriverWait(driver, 12).until(lambda d: "/pendaftaran" in d.current_url)

        # TC-SLG-007: Pendaftar umum ditolak di /staff/login tanpa menyimpan auth_token
        driver.execute_script("localStorage.clear();")
        driver.get(f"{base_url}/staff/login")
        WebDriverWait(driver, 10).until(
            EC.visibility_of_element_located((By.CSS_SELECTOR, "input#email"))
        ).send_keys(unique_email)
        driver.find_element(By.CSS_SELECTOR, "input#password").send_keys("password123")
        driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()

        alert_el = WebDriverWait(driver, 10).until(
            EC.visibility_of_element_located((By.CSS_SELECTOR, "[role='alert']"))
        )
        assert "Staf Tata Usaha" in alert_el.text
        time.sleep(0.5)
        assert driver.execute_script("return localStorage.getItem('auth_token');") is None

    def test_tc_lgn_003_login_invalid_credentials(self, driver, base_url):
        """TC-LGN-003: Login dengan kredensial salah"""
        driver.get(f"{base_url}/masuk")
        email_input = WebDriverWait(driver, 10).until(
            EC.visibility_of_element_located((By.CSS_SELECTOR, "input[name='email'], input#email"))
        )
        email_input.clear()
        email_input.send_keys("user_salah@padindi.id")

        pass_input = driver.find_element(By.CSS_SELECTOR, "input[name='password'], input#password")
        pass_input.clear()
        pass_input.send_keys("passwordsalah123")

        submit_btn = driver.find_element(By.CSS_SELECTOR, "button[type='submit']")
        submit_btn.click()

        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.XPATH, "//*[contains(text(), 'salah') or contains(text(), 'tidak cocok') or contains(text(), 'Gagal') or contains(@role, 'alert')]"))
        )
        assert "/masuk" in driver.current_url

    def test_tc_lga_001_login_admin_success(self, driver, base_url):
        """TC-LGA-001: Super Admin login berhasil dan diarahkan ke /admin/dashboard"""
        driver.get(f"{base_url}/masuk")
        email_input = WebDriverWait(driver, 10).until(
            EC.visibility_of_element_located((By.CSS_SELECTOR, "input[name='email'], input#email"))
        )
        email_input.clear()
        email_input.send_keys("admin@padindi.id")

        pass_input = driver.find_element(By.CSS_SELECTOR, "input[name='password'], input#password")
        pass_input.clear()
        pass_input.send_keys("password123")

        submit_btn = driver.find_element(By.CSS_SELECTOR, "button[type='submit']")
        submit_btn.click()

        WebDriverWait(driver, 15).until(
            lambda d: "/admin/dashboard" in d.current_url or "/admin" in d.current_url
        )
        assert "/admin" in driver.current_url

    def test_tc_lpw_001_forgot_password_page(self, driver, base_url):
        """TC-LPW-001: Halaman Lupa Kata Sandi (/lupa-kata-sandi)"""
        driver.get(f"{base_url}/lupa-kata-sandi")
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.XPATH, "//*[contains(text(), 'Lupa') or contains(text(), 'Kata Sandi')]"))
        )
        assert driver.find_element(By.CSS_SELECTOR, "input[name='email'], input#email") is not None

    def test_tc_ver_001_email_verification_feedback(self, driver, base_url):
        """TC-VER-001: Halaman Verifikasi Email dengan status sukses (/verifikasi-email?verified=1)"""
        driver.get(f"{base_url}/verifikasi-email?verified=1")
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.XPATH, "//*[contains(text(), 'Berhasil') or contains(text(), 'Terverifikasi')]"))
        )
        body = driver.find_element(By.TAG_NAME, "body").text
        assert "Berhasil" in body or "Terverifikasi" in body

    def test_tc_auth_login_single_card_guest(self, driver, base_url):
        """Guest membuka /auth/login tanpa kartu ganda dan tetap menampilkan form masuk"""
        driver.delete_all_cookies()
        driver.execute_script("localStorage.clear(); sessionStorage.clear();")
        driver.get(f"{base_url}/auth/login")
        WebDriverWait(driver, 10).until(
            EC.visibility_of_element_located((By.CSS_SELECTOR, "input#email"))
        )
        double_cards = driver.find_elements(By.CSS_SELECTOR, ".shadow-float .shadow-sm")
        assert len(double_cards) == 0
