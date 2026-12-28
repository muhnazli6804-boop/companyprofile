<?php

use App\Models\Role;
use App\Models\User;
use Database\Seeders\RoleSeeder;
use Illuminate\Foundation\Testing\DatabaseTransactions;
use Illuminate\Support\Str;

uses(DatabaseTransactions::class);

it('membuat super_admin dengan password yang diketik', function () {
    $this->seed(RoleSeeder::class);
    $email = 'admin-'.Str::lower(Str::random(8)).'@example.test';

    $this->artisan('app:create-admin', ['email' => $email])
        ->expectsQuestion('Password (min. 12 karakter, huruf besar/kecil, angka)', 'KataSandiKuat123')
        ->expectsQuestion('Ulangi password', 'KataSandiKuat123')
        ->assertSuccessful();

    $user = User::where('email', $email)->firstOrFail();
    expect($user->roles->pluck('name')->all())->toBe(['super_admin'])
        ->and($user->email_verified_at)->not->toBeNull();
});

it('menolak password lemah dan tidak membuat akun', function () {
    $this->seed(RoleSeeder::class);
    $email = 'lemah-'.Str::lower(Str::random(8)).'@example.test';

    $this->artisan('app:create-admin', ['email' => $email])
        ->expectsQuestion('Password (min. 12 karakter, huruf besar/kecil, angka)', 'password123')
        ->expectsQuestion('Ulangi password', 'password123')
        ->assertFailed();

    expect(User::where('email', $email)->exists())->toBeFalse();
});

it('tidak menimpa email yang sudah ada', function () {
    $this->seed(RoleSeeder::class);
    $user = User::factory()->create();

    $this->artisan('app:create-admin', ['email' => $user->email])->assertFailed();
});
