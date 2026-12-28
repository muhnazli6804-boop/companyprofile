import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { useQueryClient } from '@tanstack/react-query';
import { ArrowLeft, AlertCircle, CheckCircle2, KeyRound, Mail, Phone, Save, ShieldCheck, User as UserIcon } from 'lucide-react';
import { apiClient } from '@/lib/api-client';
import { SeoHead } from '@/components/seo/SeoHead';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { LoadingScreen } from '@/components/ui/LoadingScreen';

interface ProfileData {
  id: number;
  name: string;
  email: string;
  phone: string | null;
  user_type: string;
  email_verified: boolean;
}

export const ApplicantProfilePage: React.FC = () => {
  const queryClient = useQueryClient();
  const [profile, setProfile] = useState<ProfileData | null>(null);
  const [name, setName] = useState('');
  const [phone, setPhone] = useState('');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    apiClient
      .get<{ data: ProfileData }>('/profile')
      .then((res) => {
        if (!active) return;
        const d = res.data.data;
        setProfile(d);
        setName(d.name || '');
        setPhone(d.phone || '');
      })
      .catch((err) => {
        if (!active) return;
        setErrorMsg(err.response?.data?.message || 'Gagal memuat informasi profil.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSuccessMsg(null);
    setErrorMsg(null);

    const trimmedName = name.trim();
    const trimmedPhone = phone.trim();

    if (!trimmedName) {
      setErrorMsg('Nama lengkap wajib diisi.');
      return;
    }
    if (trimmedPhone.length > 20) {
      setErrorMsg('Nomor telepon maksimal 20 karakter.');
      return;
    }

    setSaving(true);
    try {
      const res = await apiClient.put<{ message: string; data: ProfileData }>('/profile', {
        name: trimmedName,
        phone: trimmedPhone || null,
      });
      setProfile(res.data.data);
      setName(res.data.data.name || '');
      setPhone(res.data.data.phone || '');
      setSuccessMsg(res.data.message || 'Profil berhasil diperbarui.');
      await queryClient.invalidateQueries({ queryKey: ['currentUser'] });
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
        errObj.response?.data?.errors?.name?.[0] ||
        errObj.response?.data?.errors?.phone?.[0] ||
        errObj.response?.data?.message;
      setErrorMsg(firstErr || 'Gagal memperbarui profil.');
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return <LoadingScreen message="Memuat profil akun..." minHeight="min-h-[60vh]" />;
  }

  return (
    <div className="bg-paper min-h-screen py-8 md:py-12">
      <SeoHead title="Profil Pendaftar — Yayasan Padindi" />

      <div className="max-w-3xl mx-auto px-4 sm:px-6 space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div className="flex items-center gap-3">
            <Link
              to="/akun/pendaftaran"
              className="inline-flex items-center justify-center w-10 h-10 rounded-control bg-white border border-line text-muted hover:text-primary"
              title="Kembali ke Pendaftaran Saya"
            >
              <ArrowLeft className="w-4 h-4" />
            </Link>
            <div>
              <h1 className="font-display font-semibold text-2xl md:text-3xl text-primary">
                Profil Akun
              </h1>
              <p className="font-sans text-sm text-muted">
                Kelola informasi kontak dan identitas akun pendaftar Anda.
              </p>
            </div>
          </div>

          <Link
            to="/akun/ubah-password"
            className="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-control bg-white border border-line text-ink font-sans font-bold text-sm hover:border-primary hover:text-primary transition-colors self-start sm:self-auto"
          >
            <KeyRound className="w-4 h-4" />
            <span>Ubah Kata Sandi</span>
          </Link>
        </div>

        <div className="bg-white rounded-panel border border-line shadow-sm p-6 md:p-8 space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3 pb-5 border-b border-line">
            <div className="flex items-center gap-3">
              <div className="w-12 h-12 rounded-full bg-tint-100 text-primary flex items-center justify-center">
                <UserIcon className="w-6 h-6" />
              </div>
              <div>
                <p className="font-display font-bold text-lg text-navy">{profile?.name || '-'}</p>
                <p className="font-sans text-xs text-muted flex items-center gap-1.5">
                  <Mail className="w-3.5 h-3.5" />
                  <span>{profile?.email}</span>
                </p>
              </div>
            </div>
            <span
              className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold ${
                profile?.email_verified
                  ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                  : 'bg-amber-50 text-amber-800 border border-amber-200'
              }`}
            >
              <ShieldCheck className="w-3.5 h-3.5" />
              {profile?.email_verified ? 'Email Terverifikasi' : 'Belum Verifikasi Email'}
            </span>
          </div>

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
            <Input
              id="profile-name"
              label="Nama Lengkap"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Nama lengkap sesuai identitas"
              maxLength={150}
              required
            />

            <div>
              <label htmlFor="profile-email" className="block font-sans text-sm font-semibold text-ink mb-1.5">
                Alamat Email
              </label>
              <input
                id="profile-email"
                type="email"
                value={profile?.email || ''}
                disabled
                className="w-full px-3.5 py-2.5 rounded-control border border-line bg-paper text-muted font-sans text-sm cursor-not-allowed"
              />
              <p className="text-xs text-muted mt-1">Alamat email akun tidak dapat diubah secara mandiri.</p>
            </div>

            <Input
              id="profile-phone"
              label="Nomor Telepon / WhatsApp"
              type="tel"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              placeholder="081234567890"
              maxLength={25}
            />

            <div className="pt-2 flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-1.5 text-xs text-muted">
                <Phone className="w-3.5 h-3.5" />
                <span>Digunakan untuk informasi pengumuman pendaftaran.</span>
              </div>
              <Button type="submit" variant="primary" isLoading={saving} className="inline-flex items-center gap-2">
                <Save className="w-4 h-4" />
                <span>Simpan Perubahan</span>
              </Button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
};

export default ApplicantProfilePage;
