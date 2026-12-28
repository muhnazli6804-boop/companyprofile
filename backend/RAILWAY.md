# Deploy backend ke Railway (demo, data dummy)

Frontend di Vercel mem-proxy `/api`, `/sanctum`, `/storage` ke backend (lihat `frontend/vercel.json`),
sehingga cookie login berada di satu domain (domain Vercel). Jangan commit nilai rahasia; isi semuanya di dashboard Railway.

## Service
1. **PostgreSQL** (database Railway).
2. **App** (repo ini):
   - Root Directory: `backend` (Railpack mendeteksi Laravel lewat `artisan`; ekstensi dari `composer.json`).
   - Pre-Deploy Command: `php artisan migrate --force`
   - **Volume**: mount path `/app/storage/app`. Ini mencakup disk `private` (berkas pelamar) dan `public` (logo/unggahan CMS).
   - Networking -> Generate Domain.
   - Tanpa service worker dan tanpa cron (`QUEUE_CONNECTION=sync`, tidak ada jadwal).

## Environment variables (service App)
| Variabel | Nilai |
|---|---|
| `APP_NAME` | `Yayasan Padindi` |
| `APP_ENV` | `production` |
| `APP_DEBUG` | `false` |
| `APP_KEY` | hasil `php artisan key:generate --show` (jalankan lokal) |
| `APP_URL` | `https://<domain-railway>` |
| `FRONTEND_URL` | `https://<domain-vercel>` |
| `DB_CONNECTION` | `pgsql` |
| `DB_URL` | `${{Postgres.DATABASE_URL}}` |
| `SESSION_DRIVER` | `database` |
| `SESSION_DOMAIN` | `null` (cookie host-only milik domain Vercel) |
| `SESSION_SECURE_COOKIE` | `true` |
| `SESSION_SAME_SITE` | `lax` |
| `SANCTUM_STATEFUL_DOMAINS` | `<domain-vercel>` (host saja, tanpa `https://`) |
| `QUEUE_CONNECTION` | `sync` |
| `CACHE_STORE` | `database` |
| `FILESYSTEM_DISK` | `local` |
| `MAIL_MAILER` | `log` (email ditulis ke log, tidak terkirim) |
| `LOG_CHANNEL` | `stderr` |
| `NIK_HASH_PEPPER` | string acak panjang; buat sekali, **jangan diganti**, simpan cadangannya |
| `RAILPACK_SKIP_MIGRATIONS` | `true` (migrasi sudah di Pre-Deploy) |

Frontend (Vercel): `VITE_API_BASE_URL=/api/v1`, `VITE_USE_MOCK=false`, `VITE_APP_NAME`.
Domain Railway di `frontend/vercel.json` adalah `companyprofile-production-376cdca6.up.railway.app`; ubah di sana jika domain berganti.

## Setelah deploy pertama (sekali, lewat shell service App)
```
php artisan db:seed --class=ProductionSeeder --force
php artisan app:create-admin admin@contoh.id --name="Nama Admin"
```
`ProductionSeeder` berisi data referensi (role, permission, unit pendidikan dan periode contoh, syarat dokumen, pengaturan).
`app:create-admin` meminta password lewat input tersembunyi (min. 12 karakter, huruf besar/kecil, angka), tidak ada password bawaan.
Akun demo `password123` (`AdminUserSeeder`) tidak dibuat di production.

## Email belum diverifikasi (mode demo, `MAIL_MAILER=log`)
Verifikasi email hanya memunculkan banner di area pelamar dan membatasi admin mempromosikan pelamar menjadi admin;
pendaftaran dan unggah dokumen tidak terkunci. Cara memverifikasi akun demo tanpa mematikan fitur:
- Buka tautan verifikasi dari log Railway (cari `email/verify`; email ditulis penuh ke log), atau
- Tandai langsung: `php artisan tinker --execute="App\Models\User::where('email','pelamar@contoh.id')->update(['email_verified_at'=>now()]);"`
