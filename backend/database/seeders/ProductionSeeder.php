<?php

namespace Database\Seeders;

use Illuminate\Database\Seeder;

/**
 * Seeder untuk demo di Railway: data referensi saja, tanpa akun bawaan.
 * Unit pendidikan dan periode pendaftaran berisi data contoh bertanda "[Contoh]".
 * Admin pertama dibuat dengan `php artisan app:create-admin`.
 */
class ProductionSeeder extends Seeder
{
    public function run(): void
    {
        $this->call([
            RoleSeeder::class,
            PermissionSeeder::class,
            EducationUnitSeeder::class,
            RegistrationPeriodSeeder::class,
            DocumentRequirementSeeder::class,
            SettingSeeder::class,
        ]);
    }
}
