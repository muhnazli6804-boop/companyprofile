<?php

namespace App\Services;

use Illuminate\Http\JsonResponse;
use Illuminate\Http\UploadedFile;

class DocumentValidationService
{
    /** @var array<string, array<int, string>> */
    private const EXTENSION_MIME_MAP = [
        'pdf' => ['application/pdf'],
        'jpg' => ['image/jpeg', 'image/pjpeg'],
        'jpeg' => ['image/jpeg', 'image/pjpeg'],
        'png' => ['image/png'],
    ];

    /**
     * Validasi ukuran dan kecocokan ketat ekstensi + MIME nyata berkas unggahan.
     * Mengembalikan JsonResponse 422 jika tidak valid, atau null jika lolos.
     */
    public static function validateUploadedFile(UploadedFile $file, int $maxSizeKb, string $allowedMimes): ?JsonResponse
    {
        if (($file->getSize() / 1024) > $maxSizeKb) {
            $maxMb = round($maxSizeKb / 1024, 1);

            return response()->json([
                'message' => "Ukuran berkas melebihi batas maksimal ({$maxMb} MB).",
                'code' => 'FILE_TOO_LARGE',
                'errors' => [
                    'file' => ["Ukuran berkas melebihi batas maksimal {$maxMb} MB."],
                ],
            ], 422);
        }

        $extension = strtolower($file->getClientOriginalExtension());
        $mime = strtolower((string) $file->getMimeType());
        $allowedList = array_filter(array_map('trim', explode(',', strtolower($allowedMimes))));

        $isAllowedExt = in_array($extension, $allowedList, true);
        $expectedMimes = self::EXTENSION_MIME_MAP[$extension] ?? [];
        $isMimeMatched = $isAllowedExt && in_array($mime, $expectedMimes, true);

        if (! $isMimeMatched) {
            return response()->json([
                'message' => "Format berkas tidak valid atau isi file tidak sesuai ekstensi. Format yang diperbolehkan: {$allowedMimes}.",
                'code' => 'INVALID_FILE_TYPE',
                'errors' => [
                    'file' => ["Format berkas tidak valid atau isi file tidak sesuai ekstensi. Gunakan {$allowedMimes}."],
                ],
            ], 422);
        }

        return null;
    }
}
