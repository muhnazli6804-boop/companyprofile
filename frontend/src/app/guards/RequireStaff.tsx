import React from 'react';
import { Navigate, Outlet } from 'react-router-dom';
import { useCurrentUser } from '@/features/auth/permissions';
import { LoadingScreen } from '@/components/ui/LoadingScreen';

export const RequireStaff: React.FC = () => {
  const { data: user, isLoading, isError } = useCurrentUser();

  if (isLoading) {
    return <LoadingScreen message="Memeriksa akses portal Staff..." minHeight="min-h-screen" />;
  }

  // Jika belum login atau token tidak valid, arahkan ke halaman masuk terpadu
  if (isError || !user) {
    return <Navigate to="/masuk" replace />;
  }

  // Jika akun adalah pendaftar umum (bukan admin/staff internal), arahkan ke akun pendaftaran
  if (user.user_type !== 'admin') {
    return <Navigate to="/akun" replace />;
  }

  // Role Guru memiliki area kerja tersendiri di Dashboard Guru (/guru/dashboard), terpisah dari portal Staff
  const isGuruOnly = Boolean(user.roles?.includes('guru') && !user.roles?.includes('staff') && !user.roles?.includes('super_admin'));
  if (isGuruOnly) {
    return <Navigate to="/guru/dashboard" replace />;
  }

  return <Outlet />;
};

export default RequireStaff;
