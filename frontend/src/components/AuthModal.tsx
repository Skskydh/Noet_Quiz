import React, { useState } from 'react';
import { X, Loader2 } from 'lucide-react';
import { apiFetch, setToken, User } from '../lib/api';
import { NoetAvatar } from './NoetMascot';

interface Props {
  initialMode?: 'login' | 'register';
  onClose: () => void;
  onAuthenticated: (user: User) => void;
}

export const AuthModal: React.FC<Props> = ({ initialMode = 'login', onClose, onAuthenticated }) => {
  const [mode, setMode] = useState<'login' | 'register'>(initialMode);
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const endpoint = mode === 'login' ? '/api/auth/login' : '/api/auth/register';
      const payload = mode === 'login' ? { email, password } : { name, email, password };
      const res = await apiFetch<{ token: string; user: User }>(endpoint, {
        method: 'POST',
        body: JSON.stringify(payload),
      });
      setToken(res.token);
      onAuthenticated(res.user);
    } catch (err: any) {
      setError(err.message || 'Terjadi kesalahan, coba lagi.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div
        className="clay-card animate-pop"
        style={{ width: '100%', maxWidth: 430, padding: 30, position: 'relative' }}
        onClick={(e) => e.stopPropagation()}
      >
        <button
          onClick={onClose}
          aria-label="Tutup"
          style={{
            position: 'absolute',
            right: 18,
            top: 18,
            background: '#f5efe6',
            border: 'none',
            borderRadius: 999,
            width: 34,
            height: 34,
            cursor: 'pointer',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
          }}
        >
          <X size={18} />
        </button>

        <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', textAlign: 'center', marginBottom: 22 }}>
          <div className="animate-float">
            <NoetAvatar variant="noet" size={68} />
          </div>
          <h2 className="font-display" style={{ fontSize: 26, margin: '10px 0 4px' }}>
            {mode === 'login' ? 'Selamat datang kembali!' : 'Kenalan sama Noet!'}
          </h2>
          <p style={{ margin: 0, fontSize: 13.5, color: 'var(--ink-muted)' }}>
            {mode === 'login'
              ? 'Masuk untuk membuka histori chat dan perkembangan belajarmu.'
              : 'Buat akun gratis supaya progres belajarmu tersimpan rapi.'}
          </p>
        </div>

        <div
          style={{
            display: 'grid',
            gridTemplateColumns: '1fr 1fr',
            gap: 6,
            padding: 5,
            borderRadius: 999,
            background: '#f4efe6',
            marginBottom: 18,
          }}
        >
          <button
            type="button"
            className="clay-btn"
            style={{
              padding: '8px 12px',
              fontSize: 13.5,
              background: mode === 'login' ? '#fff' : 'transparent',
              color: mode === 'login' ? 'var(--ink)' : 'var(--ink-muted)',
              boxShadow: mode === 'login' ? '0 4px 10px -6px rgba(0,0,0,0.2)' : 'none',
            }}
            onClick={() => { setMode('login'); setError(''); }}
          >
            Masuk
          </button>
          <button
            type="button"
            className="clay-btn"
            style={{
              padding: '8px 12px',
              fontSize: 13.5,
              background: mode === 'register' ? '#fff' : 'transparent',
              color: mode === 'register' ? 'var(--ink)' : 'var(--ink-muted)',
              boxShadow: mode === 'register' ? '0 4px 10px -6px rgba(0,0,0,0.2)' : 'none',
            }}
            onClick={() => { setMode('register'); setError(''); }}
          >
            Daftar Akun
          </button>
        </div>

        <form onSubmit={submit} style={{ display: 'flex', flexDirection: 'column', gap: 13 }}>
          {mode === 'register' && (
            <div>
              <label style={{ display: 'block', fontSize: 12.5, fontWeight: 700, marginBottom: 5 }}>
                Nama Lengkap
              </label>
              <input
                className="form-input"
                placeholder="Contoh: Salma Nur Oktavia"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
              />
            </div>
          )}
          <div>
            <label style={{ display: 'block', fontSize: 12.5, fontWeight: 700, marginBottom: 5 }}>
              Email
            </label>
            <input
              type="email"
              className="form-input"
              placeholder="nama@email.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </div>
          <div>
            <label style={{ display: 'block', fontSize: 12.5, fontWeight: 700, marginBottom: 5 }}>
              Password
            </label>
            <input
              type="password"
              className="form-input"
              placeholder="Minimal 6 karakter"
              minLength={mode === 'register' ? 6 : undefined}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </div>

          {error && (
            <div
              style={{
                background: '#ffedd5',
                border: '1.5px solid #fdba74',
                color: '#9a3412',
                borderRadius: 12,
                padding: '9px 12px',
                fontSize: 13,
                fontWeight: 600,
              }}
            >
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="clay-btn clay-btn-orange"
            style={{ width: '100%', padding: '13px 18px', fontSize: 15, marginTop: 4 }}
          >
            {loading && <Loader2 size={16} className="animate-spin" />}
            {mode === 'login' ? 'Masuk ke Noet' : 'Daftar & Mulai Belajar'}
          </button>
        </form>
      </div>
    </div>
  );
};
