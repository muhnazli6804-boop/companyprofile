<?php

namespace App\Console\Commands;

use App\Models\Role;
use App\Models\User;
use Illuminate\Console\Command;
use Illuminate\Support\Facades\Validator;
use Illuminate\Validation\Rules\Password;

class CreateAdmin extends Command
{
    protected $signature = 'app:create-admin {email : Email admin} {--name=Administrator : Nama tampilan}';

    protected $description = 'Buat akun super_admin dengan password yang diketik langsung (tidak disimpan di riwayat shell).';

    public function handle(): int
    {
        $email = mb_strtolower(trim($this->argument('email')));

        if (User::whereRaw('lower(email) = ?', [$email])->exists()) {
            $this->error('Email sudah terdaftar; akun tidak diubah.');

            return self::FAILURE;
        }

        $role = Role::where('name', 'super_admin')->first();
        if (! $role) {
            $this->error('Role super_admin belum ada. Jalankan: php artisan db:seed --class=ProductionSeeder --force');

            return self::FAILURE;
        }

        // Tanpa TTY (--no-interaction) secret() mengembalikan kosong sehingga validasi gagal; aman.
        $password = (string) $this->secret('Password (min. 12 karakter, huruf besar/kecil, angka)');
        $confirm = (string) $this->secret('Ulangi password');

        $validator = Validator::make(
            ['email' => $email, 'password' => $password, 'password_confirmation' => $confirm],
            [
                'email' => ['required', 'email'],
                'password' => ['required', 'confirmed', Password::min(12)->mixedCase()->numbers()],
            ]
        );
        if ($validator->fails()) {
            foreach ($validator->errors()->all() as $message) {
                $this->error($message);
            }

            return self::FAILURE;
        }

        $user = User::create([
            'name' => $this->option('name'),
            'email' => $email,
            'password' => $password,
            'user_type' => 'admin',
            'is_active' => true,
            'email_verified_at' => now(),
        ]);
        $user->roles()->sync([$role->id]);

        $this->info("Admin {$email} dibuat.");

        return self::SUCCESS;
    }
}
