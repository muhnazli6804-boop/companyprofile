import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { apiClient } from '@/lib/api-client';
import { StaffLoginPage } from './StaffLoginPage';

vi.mock('@/lib/api-client', () => ({
  apiClient: { post: vi.fn(), get: vi.fn() },
  ensureCsrfCookie: vi.fn().mockResolvedValue(true),
}));

const api = vi.mocked(apiClient);

function renderStaffLogin() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={['/staff/login']}>
        <Routes>
          <Route path="/staff/login" element={<StaffLoginPage />} />
          <Route path="/staff/dashboard" element={<div>Dashboard Staff</div>} />
          <Route path="/guru/dashboard" element={<div>Dashboard Guru</div>} />
          <Route path="/admin/dashboard" element={<div>Dashboard Admin</div>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return queryClient;
}

beforeEach(() => {
  vi.clearAllMocks();
  localStorage.clear();
});

describe('StaffLoginPage', () => {
  it('menolak pendaftar umum tanpa menyimpan token dan langsung logout di server', async () => {
    api.post
      .mockResolvedValueOnce({
        data: {
          data: {
            id: 99,
            name: 'Pendaftar Umum',
            email: 'pendaftar@example.com',
            user_type: 'applicant',
            token: 'secret-bearer-token',
          },
        },
      })
      .mockResolvedValueOnce({ data: { message: 'Berhasil keluar.' } });

    const queryClient = renderStaffLogin();
    const user = userEvent.setup();

    await user.type(screen.getByLabelText(/Alamat Email/i), 'pendaftar@example.com');
    await user.type(screen.getByLabelText(/Kata Sandi/i), 'password123');
    await user.click(screen.getByRole('button', { name: /Masuk sekarang/i }));

    expect(await screen.findByRole('alert')).toHaveTextContent(
      /Halaman ini khusus untuk Akun Staf Tata Usaha/i,
    );
    expect(localStorage.getItem('auth_token')).toBeNull();
    expect(localStorage.getItem('auth_session_hint')).toBeNull();
    expect(api.post).toHaveBeenCalledWith(
      '/auth/logout',
      {},
      { headers: { Authorization: 'Bearer secret-bearer-token' } },
    );
    expect(queryClient.getQueryData(['currentUser'])).toBeUndefined();
  });

  it('mengarahkan akun staff ke /staff/dashboard dan menyetel session hint', async () => {
    localStorage.setItem('auth_token', 'stale-token');
    api.post.mockResolvedValueOnce({
      data: {
        data: {
          id: 2,
          name: 'Staf Tata Usaha',
          email: 'staff@padindi.id',
          user_type: 'admin',
        },
      },
    });
    api.get.mockResolvedValueOnce({
      data: {
        data: {
          id: 2,
          name: 'Staf Tata Usaha',
          email: 'staff@padindi.id',
          user_type: 'admin',
          roles: ['staff'],
          permissions: ['dashboard.view'],
        },
      },
    });

    renderStaffLogin();
    const user = userEvent.setup();

    await user.type(screen.getByLabelText(/Alamat Email/i), 'staff@padindi.id');
    await user.type(screen.getByLabelText(/Kata Sandi/i), 'password123');
    await user.click(screen.getByRole('button', { name: /Masuk sekarang/i }));

    await waitFor(() => {
      expect(screen.getByText('Dashboard Staff')).toBeInTheDocument();
    });
    expect(localStorage.getItem('auth_token')).toBeNull();
    expect(localStorage.getItem('auth_session_hint')).toBe('1');
  });

  it('mengarahkan akun guru ke /guru/dashboard', async () => {
    api.post.mockResolvedValueOnce({
      data: {
        data: {
          id: 3,
          name: 'Guru Padindi',
          email: 'guru@padindi.id',
          user_type: 'admin',
        },
      },
    });
    api.get.mockResolvedValueOnce({
      data: {
        data: {
          id: 3,
          name: 'Guru Padindi',
          email: 'guru@padindi.id',
          user_type: 'admin',
          roles: ['guru'],
          permissions: ['dashboard.view', 'content.manage'],
        },
      },
    });

    renderStaffLogin();
    const user = userEvent.setup();

    await user.type(screen.getByLabelText(/Alamat Email/i), 'guru@padindi.id');
    await user.type(screen.getByLabelText(/Kata Sandi/i), 'password123');
    await user.click(screen.getByRole('button', { name: /Masuk sekarang/i }));

    await waitFor(() => {
      expect(screen.getByText('Dashboard Guru')).toBeInTheDocument();
    });
  });
});
