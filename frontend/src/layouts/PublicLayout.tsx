/**
 * PublicLayout — tata letak halaman publik.
 * Sesuai prompt bagian 3.1, 3.7 dan DESIGN.md.
 *
 * - Navbar putih dengan logo, tautan jangkar, tombol menu mobile
 * - Tautan "Lompat ke konten utama" di paling awal
 * - Footer minimal: hak cipta di latar Biru Dalam
 * - Navbar lengket (sticky) dengan scroll-margin-top pada tiap bagian
 * - Mobile: tombol disclosure (aria-expanded, aria-controls, Escape menutup)
 * - Tautan aktif (aria-current) berdasarkan intersection observer
 */
import React, { useState, useEffect, useRef, useCallback } from 'react';
import { Outlet, useLocation, Link, useNavigate } from 'react-router-dom';
import { Menu, X, User as UserIcon, LogOut } from 'lucide-react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '@/lib/api-client';
import type { ApiResponse, User } from '@/types';
import { usePublicSettings } from '@/features/public/hooks';

// Navigasi halaman beranda & publik
const NAV_LINKS = [
  { label: 'Tentang', anchor: 'tentang' },
  { label: 'Visi dan misi', anchor: 'visi-misi' },
  { label: 'Pengurus & Staf', anchor: 'pengurus' },
  { label: 'Kegiatan', anchor: 'kegiatan' },
  { label: 'Kontak', anchor: 'kontak' },
  { label: 'Pendaftaran', path: '/pendaftaran' },
] as const;

const SECTION_IDS = ['tentang', 'visi-misi', 'pengurus', 'kegiatan', 'kontak'] as const;

export const PublicLayout: React.FC = () => {
  const [menuOpen, setMenuOpen] = useState(false);
  const [activeSection, setActiveSection] = useState<string | null>(null);
  const menuButtonRef = useRef<HTMLButtonElement>(null);
  const mobileMenuRef = useRef<HTMLDivElement>(null);
  const isClickScrollingRef = useRef(false);
  const scrollTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const location = useLocation();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const isHomePage = location.pathname === '/';

  const hasAuthHint = Boolean(
    localStorage.getItem('auth_token') || localStorage.getItem('auth_session_hint'),
  );

  const { data: publicSettings } = usePublicSettings();
  const siteName = publicSettings?.site_name || 'Yayasan Padindi';
  const siteLogoUrl = publicSettings?.site_logo_url || '/images/logo.png';

  const { data: currentUser } = useQuery({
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
    staleTime: 5 * 60 * 1000,
  });

  const isStaffOnly = Boolean(
    currentUser?.user_type === 'admin' &&
    currentUser.roles?.includes('staff') &&
    !currentUser.roles?.includes('super_admin'),
  );
  const isGuruOnly = Boolean(
    currentUser?.user_type === 'admin' &&
      currentUser.roles?.includes('guru') &&
      !currentUser.roles?.includes('staff') &&
      !currentUser.roles?.includes('super_admin'),
  );
  const accountHref =
    currentUser?.user_type === 'admin'
      ? isStaffOnly
        ? '/staff/dashboard'
        : isGuruOnly
          ? '/guru/dashboard'
          : '/admin/dashboard'
      : '/akun/pendaftaran';
  const accountLabel =
    currentUser?.user_type === 'admin'
      ? isStaffOnly
        ? 'Portal Staf'
        : isGuruOnly
          ? 'Dashboard Guru'
          : 'Dashboard Admin'
      : 'Pendaftaran Saya';

  const handleLogout = async () => {
    try {
      await apiClient.post('/auth/logout');
    } catch {
      // Continue cleanup
    }
    localStorage.removeItem('auth_token');
    localStorage.removeItem('auth_session_hint');
    queryClient.setQueryData(['currentUser'], null);
    queryClient.removeQueries({ queryKey: ['currentUser'] });
    queryClient.invalidateQueries({
      predicate: (query) => query.queryKey[0] !== 'currentUser',
    });
    navigate('/');
  };

  // Deteksi bagian aktif saat scroll
  const updateActiveSection = useCallback(() => {
    if (!isHomePage || isClickScrollingRef.current) return;

    // 1. Cek jika scroll sudah mendekati bagian paling bawah halaman (Kontak)
    const isAtBottom =
      window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 80;
    if (isAtBottom) {
      setActiveSection('kontak');
      return;
    }

    const checkpoint = 120;

    // 2. Cek jika masih di Hero (belum mencapai section pertama 'tentang')
    const tentangEl = document.getElementById('tentang');
    if (tentangEl) {
      const rect = tentangEl.getBoundingClientRect();
      if (rect.top > checkpoint) {
        setActiveSection(null);
        return;
      }
    } else if (window.scrollY < 200) {
      setActiveSection(null);
      return;
    }

    // 3. Cari section aktif: section terakhir yang bagian atasnya sudah melewati checkpoint
    let matchedSection: string | null = null;
    for (const id of SECTION_IDS) {
      const el = document.getElementById(id);
      if (!el) continue;
      const rect = el.getBoundingClientRect();
      if (rect.top <= checkpoint) {
        matchedSection = id;
      }
    }

    if (matchedSection) {
      setActiveSection(matchedSection);
    }
  }, [isHomePage]);

  useEffect(() => {
    if (!isHomePage) return;

    let ticking = false;

    const handleScroll = () => {
      if (!ticking) {
        const raf = window.requestAnimationFrame || ((cb: FrameRequestCallback) => setTimeout(cb, 16));
        raf(() => {
          updateActiveSection();
          ticking = false;
        });
        ticking = true;
      }
    };

    window.addEventListener('scroll', handleScroll, { passive: true });
    window.addEventListener('resize', handleScroll, { passive: true });
    updateActiveSection();

    return () => {
      window.removeEventListener('scroll', handleScroll);
      window.removeEventListener('resize', handleScroll);
      if (scrollTimeoutRef.current) {
        clearTimeout(scrollTimeoutRef.current);
      }
    };
  }, [isHomePage, updateActiveSection]);

  // Tutup menu saat tautan diklik
  const handleNavLinkClick = useCallback(() => {
    setMenuOpen(false);
  }, []);

  // Gulir halus ke target (hormati prefers-reduced-motion) dengan navigasi SPA tanpa hard reload
  const handleAnchorClick = useCallback(
    (e: React.MouseEvent<HTMLAnchorElement>, anchor: string) => {
      e.preventDefault();
      handleNavLinkClick();
      setActiveSection(anchor);

      // Kunci scroll spy sementara selama animasi smooth scroll berjalan agar tidak tertimpa
      isClickScrollingRef.current = true;
      if (scrollTimeoutRef.current) {
        clearTimeout(scrollTimeoutRef.current);
      }
      scrollTimeoutRef.current = setTimeout(() => {
        isClickScrollingRef.current = false;
        updateActiveSection();
      }, 850);

      if (isHomePage) {
        const el = document.getElementById(anchor);
        if (el) {
          const prefersReduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
          el.scrollIntoView({ behavior: prefersReduced ? 'auto' : 'smooth' });
        }
      } else {
        navigate(`/#${anchor}`);
      }
    },
    [isHomePage, handleNavLinkClick, navigate, updateActiveSection]
  );

  // Gulir otomatis saat mendarat di halaman utama dengan hash
  useEffect(() => {
    if (isHomePage && location.hash) {
      const anchor = location.hash.replace('#', '');
      setActiveSection(anchor);
      isClickScrollingRef.current = true;
      if (scrollTimeoutRef.current) {
        clearTimeout(scrollTimeoutRef.current);
      }
      scrollTimeoutRef.current = setTimeout(() => {
        isClickScrollingRef.current = false;
        updateActiveSection();
      }, 850);

      const timer = setTimeout(() => {
        const el = document.getElementById(anchor);
        if (el) {
          const prefersReduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
          el.scrollIntoView({ behavior: prefersReduced ? 'auto' : 'smooth' });
        }
      }, 100);
      return () => clearTimeout(timer);
    }
  }, [isHomePage, location.hash, updateActiveSection]);

  // Tutup menu saat Escape
  useEffect(() => {
    if (!menuOpen) return;
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setMenuOpen(false);
        menuButtonRef.current?.focus();
      }
    };
    document.addEventListener('keydown', handleKey);
    return () => document.removeEventListener('keydown', handleKey);
  }, [menuOpen]);

  // Tutup menu saat klik di luar
  useEffect(() => {
    if (!menuOpen) return;
    const handleClickOutside = (e: MouseEvent) => {
      if (
        mobileMenuRef.current &&
        !mobileMenuRef.current.contains(e.target as Node) &&
        !menuButtonRef.current?.contains(e.target as Node)
      ) {
        setMenuOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [menuOpen]);

  const navLinkClass = (isActive: boolean) => `
    font-sans text-base px-1 py-2 whitespace-nowrap
    ${isActive ? 'text-primary font-bold' : 'text-ink hover:text-primary'}
    focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2
    transition-colors
  `;

  return (
    <div className="min-h-screen flex flex-col bg-paper text-ink overflow-x-clip">
      {/* Tautan "Lompat ke konten utama" */}
      <a
        href="#main-content"
        className="
          sr-only focus:not-sr-only focus:fixed focus:top-4 focus:left-4
          focus:z-[100] focus:px-4 focus:py-2 focus:rounded-control
          focus:bg-primary focus:text-white focus:font-bold
          focus:outline-none focus:ring-2 focus:ring-white
        "
      >
        Lompat ke konten utama
      </a>

      {/* Navbar (Sticky Header) */}
      <header className="bg-white border-b border-line sticky top-0 z-50 shadow-xs">
        <nav
          aria-label="Navigasi utama"
          className="max-w-content mx-auto px-4 md:px-6 lg:px-8 h-16 flex items-center justify-between"
        >
          {/* Logo / wordmark */}
          <Link
            to="/"
            className="font-display font-semibold text-xl text-primary whitespace-nowrap shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 rounded-sm"
            aria-label={`${siteName} — Beranda`}
          >
            <img
              src={siteLogoUrl}
              alt={`Logo ${siteName}`}
              width={40}
              height={40}
              className="inline-block mr-2 align-middle object-contain max-h-10"
              onError={(e) => {
                (e.target as HTMLImageElement).style.display = 'none';
              }}
            />
            {siteName}
          </Link>

          {/* Tautan desktop */}
          <div className="hidden md:flex items-center gap-6">
            {NAV_LINKS.map((item) => {
              if ('path' in item) {
                const isActive =
                  location.pathname.startsWith(item.path) ||
                  location.pathname.startsWith('/akun/pendaftaran');
                if (currentUser && currentUser.user_type !== 'admin') {
                  return (
                    <div key={item.path} className="relative group">
                      <Link
                        to={item.path}
                        aria-current={isActive ? 'page' : undefined}
                        className={navLinkClass(isActive)}
                      >
                        {item.label}
                      </Link>
                      <div className="invisible opacity-0 group-hover:visible group-hover:opacity-100 group-focus-within:visible group-focus-within:opacity-100 transition-all duration-150 absolute left-0 top-full pt-2 z-50">
                        <div className="w-52 bg-white border border-line rounded-panel shadow-float py-1.5">
                          <Link
                            to="/pendaftaran"
                            className="block px-4 py-2 text-sm font-sans text-ink hover:bg-tint-100 hover:text-primary"
                          >
                            Formulir Pendaftaran
                          </Link>
                          <Link
                            to="/akun/pendaftaran"
                            className="block px-4 py-2 text-sm font-sans font-semibold text-primary hover:bg-tint-100"
                          >
                            Pendaftaran Saya
                          </Link>
                        </div>
                      </div>
                    </div>
                  );
                }
                return (
                  <Link
                    key={item.path}
                    to={item.path}
                    aria-current={isActive ? 'page' : undefined}
                    className={navLinkClass(isActive)}
                  >
                    {item.label}
                  </Link>
                );
              }

              const href = isHomePage ? `#${item.anchor}` : `/#${item.anchor}`;
              const isActive = isHomePage
                ? activeSection === item.anchor
                : location.pathname === `/${item.anchor}` || location.pathname.startsWith(`/${item.anchor}/`);
              return (
                <a
                  key={item.anchor}
                  href={href}
                  onClick={(e) => handleAnchorClick(e, item.anchor)}
                  aria-current={isActive ? 'true' : undefined}
                  className={navLinkClass(isActive)}
                >
                  {item.label}
                </a>
              );
            })}

            {/* Menu Akun / Masuk */}
            {currentUser ? (
              currentUser.user_type === 'admin' ? (
                <div className="flex items-center gap-2 shrink-0">
                  <Link
                    to={accountHref}
                    className="inline-flex items-center justify-center gap-1.5 px-3.5 py-2 rounded-control bg-primary text-white font-sans font-bold text-sm hover:bg-primary-hover transition-colors whitespace-nowrap shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
                    style={{ minHeight: 40 }}
                  >
                    <UserIcon className="w-4 h-4 shrink-0" />
                    <span>{accountLabel}</span>
                  </Link>
                  <button
                    type="button"
                    onClick={handleLogout}
                    className="inline-flex items-center justify-center rounded-control border border-line bg-white text-muted hover:text-danger hover:border-danger/40 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-danger p-2 shrink-0"
                    style={{ minHeight: 40, minWidth: 40 }}
                    title="Keluar dari akun"
                  >
                    <LogOut className="w-4 h-4" />
                    <span className="sr-only">Keluar</span>
                  </button>
                </div>
              ) : (
                <div className="flex items-center gap-2 shrink-0">
                  <div className="relative group">
                    <Link
                      to="/akun/profil"
                      className="inline-flex items-center justify-center gap-1.5 px-3.5 py-2 rounded-control border border-line bg-white text-ink font-sans font-bold text-sm hover:border-primary hover:text-primary transition-colors whitespace-nowrap shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
                      style={{ minHeight: 40 }}
                    >
                      <UserIcon className="w-4 h-4 shrink-0" />
                      <span>Profil</span>
                    </Link>
                    <div className="invisible opacity-0 group-hover:visible group-hover:opacity-100 group-focus-within:visible group-focus-within:opacity-100 transition-all duration-150 absolute right-0 top-full pt-2 z-50">
                      <div className="w-48 bg-white border border-line rounded-panel shadow-float py-1.5">
                        <Link
                          to="/akun/profil"
                          className="block px-4 py-2 text-sm font-sans text-ink hover:bg-tint-100 hover:text-primary"
                        >
                          Profil Saya
                        </Link>
                        <Link
                          to="/akun/ubah-password"
                          className="block px-4 py-2 text-sm font-sans text-ink hover:bg-tint-100 hover:text-primary"
                        >
                          Ubah Kata Sandi
                        </Link>
                      </div>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={handleLogout}
                    className="inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-control border border-line bg-white text-ink font-sans font-bold text-sm hover:text-danger hover:border-danger/40 transition-colors whitespace-nowrap shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-danger"
                    style={{ minHeight: 40 }}
                    title="Keluar dari akun"
                  >
                    <LogOut className="w-4 h-4 shrink-0" />
                    <span>Keluar</span>
                  </button>
                </div>
              )
            ) : (
              <Link
                to="/masuk"
                className="inline-flex items-center justify-center px-4 py-2 rounded-control bg-primary text-white font-sans font-bold text-sm hover:bg-primary-hover active:bg-primary-active transition-colors whitespace-nowrap shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
                style={{ minHeight: 40 }}
              >
                Masuk
              </Link>
            )}
          </div>

          {/* Tombol menu mobile */}
          <button
            ref={menuButtonRef}
            type="button"
            aria-expanded={menuOpen}
            aria-controls="mobile-menu"
            aria-label={menuOpen ? 'Tutup menu navigasi' : 'Buka menu navigasi'}
            onClick={() => setMenuOpen((v) => !v)}
            className="
              md:hidden flex items-center justify-center
              w-11 h-11 rounded-control
              text-ink hover:text-primary hover:bg-tint-100
              focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2
            "
            style={{ minWidth: 44, minHeight: 44 }}
          >
            {menuOpen ? <X size={24} aria-hidden="true" /> : <Menu size={24} aria-hidden="true" />}
          </button>
        </nav>

        {/* Menu mobile */}
        {menuOpen && (
          <div id="mobile-menu" ref={mobileMenuRef} className="md:hidden bg-white border-t border-line">
            <nav aria-label="Menu navigasi mobile" className="flex flex-col py-2">
              {NAV_LINKS.map((item) => {
                if ('path' in item) {
                  const isActive =
                    location.pathname.startsWith(item.path) ||
                    location.pathname.startsWith('/akun/pendaftaran');
                  return (
                    <div key={item.path}>
                      <Link
                        to={item.path}
                        onClick={handleNavLinkClick}
                        aria-current={isActive ? 'page' : undefined}
                        className={`
                          block px-6 py-4 font-sans text-base
                          ${isActive ? 'text-primary font-bold bg-tint-100' : 'text-ink hover:text-primary hover:bg-tint-100'}
                          focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-primary
                        `}
                        style={{ minHeight: 44 }}
                      >
                        {item.label}
                      </Link>
                      {currentUser && currentUser.user_type !== 'admin' && (
                        <Link
                          to="/akun/pendaftaran"
                          onClick={handleNavLinkClick}
                          className="block pl-10 pr-6 py-3 font-sans text-sm font-semibold text-primary hover:bg-tint-100"
                        >
                          Pendaftaran Saya
                        </Link>
                      )}
                    </div>
                  );
                }

                const href = isHomePage ? `#${item.anchor}` : `/#${item.anchor}`;
                const isActive = isHomePage
                  ? activeSection === item.anchor
                  : location.pathname === `/${item.anchor}` || location.pathname.startsWith(`/${item.anchor}/`);
                return (
                  <a
                    key={item.anchor}
                    href={href}
                    onClick={(e) => handleAnchorClick(e, item.anchor)}
                    aria-current={isActive ? 'true' : undefined}
                    className={`
                      px-6 py-4 font-sans text-base
                      ${isActive ? 'text-primary font-bold bg-tint-100' : 'text-ink hover:text-primary hover:bg-tint-100'}
                      focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-primary
                    `}
                    style={{ minHeight: 44 }}
                  >
                    {item.label}
                  </a>
                );
              })}

              <div className="pt-2 mt-2 border-t border-line px-6 py-3">
                {currentUser ? (
                  <div className="flex flex-col gap-2">
                    {currentUser.user_type === 'admin' ? (
                      <Link
                        to={accountHref}
                        onClick={handleNavLinkClick}
                        className="font-sans font-bold text-base text-primary py-2"
                      >
                        {accountLabel}
                      </Link>
                    ) : (
                      <>
                        <Link
                          to="/akun/profil"
                          onClick={handleNavLinkClick}
                          className="font-sans font-bold text-base text-primary py-2"
                        >
                          Profil Saya
                        </Link>
                        <Link
                          to="/akun/ubah-password"
                          onClick={handleNavLinkClick}
                          className="font-sans font-semibold text-base text-ink hover:text-primary py-2"
                        >
                          Ubah Kata Sandi
                        </Link>
                      </>
                    )}
                    <button
                      type="button"
                      onClick={() => {
                        handleNavLinkClick();
                        handleLogout();
                      }}
                      className="font-sans text-base text-danger text-left py-2"
                    >
                      Keluar
                    </button>
                  </div>
                ) : (
                  <Link
                    to="/masuk"
                    onClick={handleNavLinkClick}
                    className="inline-flex items-center justify-center w-full px-4 py-3 rounded-control bg-primary text-white font-sans font-bold text-base"
                  >
                    Masuk
                  </Link>
                )}
              </div>
            </nav>
          </div>
        )}
      </header>

      {/* Konten utama */}
      <main id="main-content" className="flex-1">
        <Outlet />
      </main>

      {/* Footer minimal */}
      <footer className="bg-navy text-white py-6">
        <div className="max-w-content mx-auto px-4 md:px-6 lg:px-8 flex flex-col sm:flex-row items-center justify-between gap-2 text-center sm:text-left">
          <p className="font-sans text-sm text-white/80">&copy; {new Date().getFullYear()} {siteName}</p>
          <Link
            to="/kebijakan-privasi"
            className="font-sans text-sm text-white/80 hover:text-white underline-offset-4 hover:underline"
          >
            Kebijakan Privasi
          </Link>
        </div>
      </footer>
    </div>
  );
};
