import React from 'react';
import { Navigate, Outlet } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { apiClient } from '@/lib/api-client';
import type { ApiResponse, User } from '@/types';

export const GuestOnly: React.FC = () => {
  const hasAuthHint = Boolean(
    localStorage.getItem('auth_token') || localStorage.getItem('auth_session_hint'),
  );

  const { data, isLoading } = useQuery({
    queryKey: ['currentUser'],
    queryFn: async () => {
      try {
        const res = await apiClient.get<ApiResponse<User>>('/auth/me');
        return res.data.data;
      } catch (err: unknown) {
        const status = (err as { response?: { status?: number } })?.response?.status;
        if (status === 401) {
          localStorage.removeItem('auth_token');
          localStorage.removeItem('auth_session_hint');
        }
        return null;
      }
    },
    enabled: hasAuthHint,
    retry: false,
  });

  if (hasAuthHint && isLoading) {
    return <div className="p-8 text-center">Memuat...</div>;
  }

  if (data) {
    if (data.user_type === 'admin') {
      const roles = data.roles || [];
      const isStaffOnly = roles.includes('staff') && !roles.includes('super_admin');
      return <Navigate to={isStaffOnly ? '/staff/dashboard' : '/admin/dashboard'} replace />;
    }
    return <Navigate to="/akun/pendaftaran" replace />;
  }

  return <Outlet />;
};
