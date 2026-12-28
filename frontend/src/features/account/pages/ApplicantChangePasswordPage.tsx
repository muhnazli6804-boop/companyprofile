import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertCircle, ArrowLeft, CheckCircle2, Eye, EyeOff, KeyRound, Save } from 'lucide-react';
import { apiClient } from '@/lib/api-client';
import { SeoHead } from '@/components/seo/SeoHead';
import { Button } from '@/components/ui/Button';

export const ApplicantChangePasswordPage: React.FC = () => {
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');

  const [showCurrent, setShowCurrent] = useState(false);
  const [showNew, setShowNew] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);

  const [saving, setSaving] = useState(false);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSuccessMsg(null);
    setErrorMsg(null);

    if (!currentPassword) {
      setErrorMsg('Kata sandi saat ini wajib diisi.');
      return;
    }
    if (newPassword.length < 8) {
      setErrorMsg('Kata sandi baru minimal 8 karakter.');
      return;
    }
    if (newPassword !== confirmPassword) {
      setErrorMsg('Konfirmasi kata sandi baru tidak cocok.');
      return;
    }

    setSaving(true);
    try {
      const res = await apiClient.put<{ message: string }>('/auth/password', {
        current_password: currentPassword,
        password: newPassword,
        password_confirmation: confirmPassword,
      });
      setSuccessMsg(res.data?.message || 'Kata sandi berhasil diperbarui.');
      setCurrentPassword('');
      setNewPassword('');
      setConfirmPassword('');
    } catch (err: unknown) {
      const errObj = err as {
        response?: {
          data?: {
            message?: string;
            errors?: Record<string, string[]>;
          };
        };
      };
      const firstErr =
        errObj.response?.data?.errors?.current_password?.[0] ||
        errObj.response?.data?.errors?.password?.[0] ||
        errObj.response?.data?.message;
      setErrorMsg(firstErr || 'Gagal memperbarui kata sandi. Pastikan kata sandi saat ini benar.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="bg-paper min-h-screen py-8 md:py-12">
      <SeoHead title="Ubah Kata Sandi — Yayasan Padindi" />

      <div className="max-w-xl mx-auto px-4 sm:px-6 space-y-6">
        <div className="flex items-center gap-3">
          <Link
            to="/akun/profil"
            className="inline-flex items-center justify-center w-10 h-10 rounded-control bg-white border border-line text-muted hover:text-primary"
            title="Kembali ke Profil"
          >
            <ArrowLeft className="w-4 h-4" />
          </Link>
          <div>
            <h1 className="font-display font-semibold text-2xl text-primary flex items-center gap-2">
              <KeyRound className="w-5 h-5" />
              <span>Ubah Kata Sandi</span>
            </h1>
            <p className="font-sans text-sm text-muted">
              Perbarui kata sandi akun pendaftar Anda secara berkala demi keamanan.
            </p>
          </div>
        </div>

        <div className="bg-white rounded-panel border border-line shadow-sm p-6 md:p-8 space-y-5">
          {successMsg && (
            <div
              role="status"
              className="flex items-center gap-2 p-3.5 bg-emerald-50 border border-emerald-200 rounded-control text-emerald-800 text-sm font-sans"
            >
              <CheckCircle2 className="w-5 h-5 flex-shrink-0 text-emerald-600" />
              <span>{successMsg}</span>
            </div>
          )}

          {errorMsg && (
            <div
              role="alert"
              className="flex items-center gap-2 p-3.5 bg-tint-100 border border-danger/30 rounded-control text-danger text-sm font-sans"
            >
              <AlertCircle className="w-5 h-5 flex-shrink-0" />
              <span>{errorMsg}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4" noValidate>
            <div>
              <label htmlFor="current_password" className="block font-sans text-sm font-semibold text-ink mb-1.5">
                Kata Sandi Saat Ini <span className="text-danger">*</span>
              </label>
              <div className="relative">
                <input
                  id="current_password"
                  type={showCurrent ? 'text' : 'password'}
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                  autoComplete="current-password"
                  placeholder="Masukkan kata sandi saat ini"
                  className="w-full px-3.5 py-2.5 pr-10 rounded-control border border-line bg-white font-sans text-sm text-ink focus:outline-none focus:ring-2 focus:ring-primary"
                />
                <button
                  type="button"
                  onClick={() => setShowCurrent((v) => !v)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-muted hover:text-ink"
                  aria-label="Tampilkan atau sembunyikan kata sandi saat ini"
                >
                  {showCurrent ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </div>

            <div>
              <label htmlFor="new_password" className="block font-sans text-sm font-semibold text-ink mb-1.5">
                Kata Sandi Baru <span className="text-danger">*</span>
              </label>
              <div className="relative">
                <input
                  id="new_password"
                  type={showNew ? 'text' : 'password'}
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  autoComplete="new-password"
                  placeholder="Minimal 8 karakter"
                  className="w-full px-3.5 py-2.5 pr-10 rounded-control border border-line bg-white font-sans text-sm text-ink focus:outline-none focus:ring-2 focus:ring-primary"
                />
                <button
                  type="button"
                  onClick={() => setShowNew((v) => !v)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-muted hover:text-ink"
                  aria-label="Tampilkan atau sembunyikan kata sandi baru"
                >
                  {showNew ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </div>

            <div>
              <label htmlFor="confirm_password" className="block font-sans text-sm font-semibold text-ink mb-1.5">
                Konfirmasi Kata Sandi Baru <span className="text-danger">*</span>
              </label>
              <div className="relative">
                <input
                  id="confirm_password"
                  type={showConfirm ? 'text' : 'password'}
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  autoComplete="new-password"
                  placeholder="Ulangi kata sandi baru"
                  className="w-full px-3.5 py-2.5 pr-10 rounded-control border border-line bg-white font-sans text-sm text-ink focus:outline-none focus:ring-2 focus:ring-primary"
                />
                <button
                  type="button"
                  onClick={() => setShowConfirm((v) => !v)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-muted hover:text-ink"
                  aria-label="Tampilkan atau sembunyikan konfirmasi kata sandi"
                >
                  {showConfirm ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </div>

            <div className="pt-2">
              <Button type="submit" variant="primary" isLoading={saving} className="w-full inline-flex items-center justify-center gap-2">
                <Save className="w-4 h-4" />
                <span>Simpan Kata Sandi Baru</span>
              </Button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
};

export default ApplicantChangePasswordPage;
