<?php

namespace App\Services;

use App\Models\PeriodUnitQuota;
use App\Models\StudentApplication;

class QuotaService
{
    /**
     * Cek apakah kuota unit pendidikan pada periode pendaftaran tertentu telah penuh.
     * Jika tidak ada konfigurasi PeriodUnitQuota, kuota dianggap belum dibatasi.
     */
    public static function isQuotaFull(int $periodId, int $educationUnitId): bool
    {
        $quotaRow = PeriodUnitQuota::where('registration_period_id', $periodId)
            ->where('education_unit_id', $educationUnitId)
            ->first();

        if (! $quotaRow) {
            return false;
        }

        if ((int) $quotaRow->quota <= 0) {
            return true;
        }

        $filledCount = StudentApplication::where('registration_period_id', $periodId)
            ->where('education_unit_id', $educationUnitId)
            ->whereIn('status', array_map(fn ($s) => $s->value, DashboardSummary::QUOTA_FILLED_STATUSES))
            ->count();

        return $filledCount >= (int) $quotaRow->quota;
    }
}
