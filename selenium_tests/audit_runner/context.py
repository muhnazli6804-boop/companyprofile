"""
Shared execution context, Selenium WebDriver manager, API session helpers,
screenshot evidence collector, and Laravel DB test-state helpers.
"""
import os
import json
import time
import urllib.parse
import subprocess
import requests
from selenium import webdriver
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BACKEND_DIR = os.path.join(ROOT_DIR, "backend")
EVIDENCE_DIR = os.path.join(ROOT_DIR, "selenium_tests", "evidence")
SCREENSHOT_DIR = os.path.join(EVIDENCE_DIR, "screenshots")
LOG_FILE = os.path.join(BACKEND_DIR, "storage", "logs", "laravel.log")

FRONTEND_URL = os.environ.get("TEST_FRONTEND_URL", "http://127.0.0.1:5174")
BACKEND_URL = os.environ.get("TEST_BACKEND_URL", "http://127.0.0.1:8001")
API_URL = f"{FRONTEND_URL}/api/v1"
DB_NAME = os.environ.get("TEST_DB_DATABASE", "padindi_test")


def run_php(code: str) -> str:
    """Execute PHP script with bootstrapped Laravel app against padindi_test."""
    env = os.environ.copy()
    env["DB_DATABASE"] = DB_NAME
    env["APP_URL"] = BACKEND_URL
    env["FRONTEND_URL"] = FRONTEND_URL
    wrapped = (
        "<?php\n"
        "require 'vendor/autoload.php';\n"
        "$app = require 'bootstrap/app.php';\n"
        "$app->make(Illuminate\\Contracts\\Console\\Kernel::class)->bootstrap();\n"
        + code
    )
    res = subprocess.run(
        ["php"],
        input=wrapped,
        text=True,
        capture_output=True,
        cwd=BACKEND_DIR,
        env=env,
        timeout=30,
    )
    if res.returncode != 0:
        raise RuntimeError(f"PHP error: {res.stderr}\n{res.stdout}")
    return res.stdout.strip()


class AuditContext:
    def __init__(self):
        os.makedirs(SCREENSHOT_DIR, exist_ok=True)
        self.results = {}
        self.drivers = []
        self.state = {}
        self.screenshots_taken = []

    def record(
        self,
        tc_id: str,
        status: str,
        note: str,
        expected_override: str = None,
        steps_override: list = None,
        screenshot: str = None,
    ):
        assert status in ("Pass", "Fail"), f"Invalid status {status}"
        self.results[tc_id] = {
            "case_id": tc_id,
            "status": status,
            "note": note,
            "expected_override": expected_override,
            "steps_override": steps_override,
            "screenshot": screenshot,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        }

    def run_tc(self, tc_id: str, fn):
        try:
            res = fn()
            if res is None and tc_id in self.results:
                return
            if isinstance(res, tuple):
                status, note = res[0], res[1]
                if len(res) >= 4:
                    extra = {"expected_override": res[2], "screenshot": res[3]}
                elif len(res) == 3:
                    extra = res[2] if isinstance(res[2], dict) else {"expected_override": res[2]}
                else:
                    extra = {}
            else:
                status, note, extra = "Pass", str(res), {}
            self.record(
                tc_id,
                status,
                note,
                expected_override=extra.get("expected_override"),
                steps_override=extra.get("steps_override"),
                screenshot=extra.get("screenshot"),
            )
        except Exception as e:
            self.record(tc_id, "Fail", f"Exception: {type(e).__name__}: {str(e)[:260]}")

    def make_driver(self, width=1366, height=768):
        opts = ChromeOptions()
        opts.add_argument("--headless=new")
        opts.add_argument(f"--window-size={width},{height}")
        opts.add_argument("--no-sandbox")
        opts.add_argument("--disable-dev-shm-usage")
        opts.add_argument("--disable-gpu")
        opts.set_capability("goog:loggingPrefs", {"browser": "ALL"})
        d = webdriver.Chrome(options=opts)
        d.implicitly_wait(4)
        self.drivers.append(d)
        return d

    def snap(self, driver, name: str) -> str:
        safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in name)
        rel = os.path.join("screenshots", f"{safe}.png")
        full = os.path.join(EVIDENCE_DIR, rel)
        try:
            driver.save_screenshot(full)
            self.screenshots_taken.append(rel)
            return rel
        except Exception:
            return None

    def close_all(self):
        for d in self.drivers:
            try:
                svc = getattr(d, "service", None)
                if svc is not None and getattr(svc, "process", None) is not None:
                    svc.process.kill()
            except Exception:
                pass
        self.drivers = []

    def api_session(self, bearer_token: str = None, stateful: bool = False) -> requests.Session:
        s = requests.Session()
        s.headers.update({"Accept": "application/json"})
        if stateful:
            s.headers.update({
                "Origin": FRONTEND_URL,
                "Referer": f"{FRONTEND_URL}/",
            })
        if bearer_token:
            s.headers["Authorization"] = f"Bearer {bearer_token}"
        return s

    def csrf_refresh(self, s: requests.Session):
        s.headers.update({"Origin": FRONTEND_URL, "Referer": f"{FRONTEND_URL}/"})
        s.get(f"{FRONTEND_URL}/sanctum/csrf-cookie", timeout=10)
        raw = s.cookies.get("XSRF-TOKEN")
        if raw:
            s.headers["X-XSRF-TOKEN"] = urllib.parse.unquote(raw)

    def api_login_admin(self, email: str, password: str = "password123") -> requests.Session:
        s = self.api_session(stateful=True)
        self.csrf_refresh(s)
        r = s.post(f"{API_URL}/auth/login", json={"email": email, "password": password}, timeout=10)
        if r.status_code != 200:
            raise RuntimeError(f"Admin API login failed for {email}: {r.status_code} {r.text}")
        self.csrf_refresh(s)
        return s

    def api_login_applicant(self, email: str, password: str = "password123") -> tuple[requests.Session, str]:
        s = self.api_session(stateful=False)
        r = s.post(f"{API_URL}/auth/login", json={"email": email, "password": password}, timeout=10)
        if r.status_code != 200:
            raise RuntimeError(f"Applicant API login failed for {email}: {r.status_code} {r.text}")
        token = r.json()["data"]["token"]
        s.cookies.clear()
        s.headers.pop("X-XSRF-TOKEN", None)
        s.headers["Authorization"] = f"Bearer {token}"
        return s, token

    def browser_login(self, driver, email: str, password: str = "password123", url_path: str = "/masuk"):
        driver.delete_all_cookies()
        driver.get(f"{FRONTEND_URL}{url_path}")
        driver.execute_script("localStorage.clear(); sessionStorage.clear();")
        driver.get(f"{FRONTEND_URL}{url_path}")
        WebDriverWait(driver, 10).until(EC.visibility_of_element_located((By.CSS_SELECTOR, "#email"))).send_keys(email)
        driver.find_element(By.CSS_SELECTOR, "#password").send_keys(password)
        driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
        WebDriverWait(driver, 15).until(lambda drv: url_path not in drv.current_url or len(drv.find_elements(By.CSS_SELECTOR, "[role='alert']")) > 0)
        time.sleep(0.5)
        return url_path not in driver.current_url

    def setup_test_accounts(self):
        out = run_php("""
use App\\Models\\Role;
use App\\Models\\User;
use App\\Models\\EducationUnit;
use App\\Models\\RegistrationPeriod;
use App\\Models\\TeacherVacancy;
use Illuminate\\Support\\Facades\\Hash;

$mk = function($email, $name, $type, $active, $verified, $roles) {
    $u = User::updateOrCreate(
        ['email' => $email],
        [
            'name' => $name,
            'phone' => '081234567890',
            'password' => Hash::make('password123'),
            'user_type' => $type,
            'is_active' => $active,
            'email_verified_at' => $verified ? now() : null,
        ]
    );
    if ($roles) {
        $ids = Role::whereIn('name', $roles)->pluck('id')->toArray();
        $u->roles()->sync($ids);
    } else {
        $u->roles()->sync([]);
    }
    return $u->id;
};

$sa = $mk('admin@padindi.id', '[Contoh] Administrator Yayasan', 'admin', true, true, ['super_admin']);
$reg = $mk('admin_reg_test@padindi.id', 'Admin Pendaftaran Test', 'admin', true, true, ['admin_registration']);
$cnt = $mk('admin_cnt_test@padindi.id', 'Admin Konten Test', 'admin', true, true, ['admin_content']);
$inact_adm = $mk('admin_inactive@padindi.id', 'Admin Nonaktif Test', 'admin', false, true, ['admin_content']);
$appA = $mk('pendaftar_a@padindi.id', 'Pendaftar A Test', 'applicant', true, true, []);
$appB = $mk('pendaftar_b@padindi.id', 'Pendaftar B Test', 'applicant', true, true, []);
$appUnver = $mk('pendaftar_unver@padindi.id', 'Pendaftar Belum Verif', 'applicant', true, false, []);
$appInact = $mk('pendaftar_inactive@padindi.id', 'Pendaftar Nonaktif', 'applicant', false, true, []);

$units = EducationUnit::where('is_active', true)->pluck('id', 'slug');
$period = RegistrationPeriod::where('is_active', true)->first();
$vac = TeacherVacancy::where('is_published', true)->first();
if (!$vac && $units->count() > 0) {
    $vac = TeacherVacancy::create([
        'title' => 'Guru Matematika Test',
        'slug' => 'guru-matematika-test',
        'education_unit_id' => $units->first(),
        'subject' => 'Matematika',
        'employment_type' => 'full_time',
        'quota' => 2,
        'opens_at' => now()->subDays(2),
        'closes_at' => now()->addDays(30),
        'is_published' => true,
    ]);
}

echo json_encode([
    'super_admin_id' => $sa,
    'admin_reg_id' => $reg,
    'admin_cnt_id' => $cnt,
    'admin_inactive_id' => $inact_adm,
    'applicant_a_id' => $appA,
    'applicant_b_id' => $appB,
    'applicant_unver_id' => $appUnver,
    'applicant_inactive_id' => $appInact,
    'unit_id' => $units->first(),
    'unit_slug' => $units->keys()->first(),
    'period_id' => $period ? $period->id : null,
    'vacancy_id' => $vac ? $vac->id : null,
]);
""")
        self.state = json.loads(out)
        return self.state
