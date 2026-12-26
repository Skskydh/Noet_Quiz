import React, { useState } from 'react';
import { ArrowRight, Sparkles } from 'lucide-react';
import { QuboHeroMascot, QuboAvatar, ClayIdeaIcon, ClayMatrixIcon, ClayChartIcon, FikoMood } from './QuboMascot';

interface Props {
  onOpenAuth: (mode: 'login' | 'register', initialPrompt?: string) => void;
  modelReady: boolean;
  bankStats: { questions: number; topics: number };
}

export const LandingPage: React.FC<Props> = ({ onOpenAuth, bankStats }) => {
  const [heroPrompt, setHeroPrompt] = useState('');

  const handleHeroSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onOpenAuth('register', heroPrompt.trim() || undefined);
  };

  const expressions: Array<{ mood: FikoMood; variant: 'mudah' | 'sedang' | 'sulit' | 'qubo' | 'master'; label: string; desc: string }> = [
    { mood: 'happy', variant: 'qubo', label: 'Moni', desc: 'Komputer CRT · Otak AI pembuat soal' },
    { mood: 'think', variant: 'master', label: 'Fiko', desc: 'Rubah cerdik · Pembahas konteks' },
    { mood: 'work', variant: 'sulit', label: 'Zapi', desc: 'Bintang spark · Level sulit & ide' },
    { mood: 'encourage', variant: 'sedang', label: 'Buka', desc: 'Topi menara & hati · Penyemangat' },
    { mood: 'trophy', variant: 'mudah', label: 'Tiko', desc: 'Telinga lebar · Fokus & pencatat' },
  ];

  return (
    <div className="clay-bg" style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column' }}>
      {/* Band 1: Soft Morning Sky-Blue Hero + 3 Animated Walking Fox Mascots (Miomo by Meimo vibe!) */}
      <section className="sky-hero-band">
        <div className="hero-wrap" style={{ position: 'relative', zIndex: 2 }}>
          <nav className="nav-bar">
            <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              <QuboAvatar variant="qubo" mood="happy" size={40} />
              <span className="font-display" style={{ fontSize: 28, fontWeight: 700, letterSpacing: '-0.02em', color: '#3B4D9B' }}>
                Noet
              </span>
            </div>

            <div className="nav-links">
              <a href="#fitur" className="nav-link" style={{ textDecoration: 'none' }}>Fitur</a>
              <a href="#fiko" className="nav-link" style={{ textDecoration: 'none' }}>Maskot</a>
              <a href="#squad" className="nav-link" style={{ textDecoration: 'none' }}>Level Belajar</a>
            </div>

            <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              <button className="nav-link" onClick={() => onOpenAuth('login')}>
                Masuk
              </button>
              <button
                className="clay-btn clay-btn-ink"
                style={{ padding: '10px 22px', fontSize: 14 }}
                onClick={() => onOpenAuth('register')}
              >
                Mulai Belajar
              </button>
            </div>
          </nav>

          {/* Hero Copy */}
          <div style={{ textAlign: 'center', paddingTop: 14 }}>
            <div
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: 7,
                padding: '6px 14px',
                borderRadius: 999,
                background: '#FFFBF4',
                border: '2px solid #4A3531',
                fontSize: 12.5,
                fontWeight: 800,
                color: '#3B4D9B',
                marginBottom: 14,
              }}
            >
              <Sparkles size={14} color="#E97E33" />
              Tim Noet: Tiko, Buka, Moni, Fiko & Zapi · {bankStats.topics || 475} Topik
            </div>

            <h1
              className="font-display"
              style={{
                fontSize: 'clamp(38px, 5.6vw, 60px)',
                fontWeight: 700,
                lineHeight: 1.05,
                letterSpacing: '-0.025em',
                margin: '0 auto 12px',
                maxWidth: 740,
                color: '#2C3454',
              }}
            >
              Belajar sedikit demi sedikit bersama Noet.
            </h1>

            <p
              style={{
                fontSize: 16.5,
                lineHeight: 1.55,
                color: '#3F4B6E',
                fontWeight: 600,
                maxWidth: 530,
                margin: '0 auto 22px',
              }}
            >
              Unggah PDF, Word, atau foto catatanmu. <strong>Moni</strong> dan teman-temannya siap membuatkan soal pilihan ganda lengkap dengan pembahasannya sesuai isi materimu.
            </p>

            {/* Centered Clean Pill Prompt Bar */}
            <form
              onSubmit={handleHeroSubmit}
              className="clay-input-pill"
              style={{
                maxWidth: 520,
                margin: '0 auto 14px',
                padding: '6px 7px 6px 20px',
                border: '2px solid #3B4D9B',
                display: 'flex',
                alignItems: 'center',
                gap: 10,
              }}
            >
              <Sparkles size={19} color="#E97E33" />
              <input
                type="text"
                placeholder="Mau belajar materi apa hari ini?"
                value={heroPrompt}
                onChange={(e) => setHeroPrompt(e.target.value)}
                style={{
                  flex: 1,
                  border: 'none',
                  outline: 'none',
                  background: 'transparent',
                  fontSize: 15,
                  color: '#2C3454',
                  fontFamily: 'var(--font-body)',
                }}
              />
              <button
                type="submit"
                className="clay-btn clay-btn-ink"
                style={{ width: 44, height: 44, padding: 0, flexShrink: 0 }}
                aria-label="Mulai belajar di Noet"
              >
                <ArrowRight size={20} strokeWidth={2.5} />
              </button>
            </form>

            {/* Quick topic pills */}
            <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'center', gap: 8, marginBottom: 18 }}>
              {['Oksigen', 'Mesin Uap', 'Musik Klasik', 'Energi Surya', 'Bilangan Prima'].map((t) => (
                <button
                  key={t}
                  type="button"
                  onClick={() => onOpenAuth('register', `Buatkan soal tentang ${t}`)}
                  style={{
                    background: '#FFFBF4',
                    border: '1.8px solid #4A3531',
                    borderRadius: 999,
                    padding: '5px 14px',
                    fontSize: 12.5,
                    fontWeight: 700,
                    color: '#4A3531',
                    cursor: 'pointer',
                  }}
                >
                  {t}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Full-width Storybook Crosswalk Scene with 5 Unique Walking Mascots */}
        <div style={{ width: '100%', lineHeight: 0, overflow: 'hidden' }}>
          <QuboHeroMascot />
        </div>
      </section>

      {/* Band 2: Warm Cream Feature Cards */}
      <section id="fitur" style={{ background: '#FFFBF4', padding: '60px 24px' }}>
        <div className="hero-wrap">
          <div style={{ textAlign: 'center', marginBottom: 32 }}>
            <h2 className="font-display" style={{ fontSize: 32, margin: '0 0 8px', color: '#2C3454' }}>
              Dari catatan jadi kuis yang paham konteks.
            </h2>
            <p style={{ margin: 0, fontSize: 15, color: 'var(--ink-muted)' }}>
              Simpel, hangat, dan dirancang biar kamu benar-benar mengerti alasan di balik setiap jawaban.
            </p>
          </div>

          <div className="feature-grid">
            <div className="clay-card-soft" style={{ padding: 26, textAlign: 'center', background: '#FFFDF7', border: '2px solid #F2DFA0' }}>
              <div style={{ display: 'flex', justifyContent: 'center', marginBottom: 14 }}>
                <ClayIdeaIcon size={80} />
              </div>
              <h3 className="font-display" style={{ fontSize: 21, margin: '0 0 8px' }}>
                Soal Pilihan Ganda Fleksibel
              </h3>
              <p style={{ margin: 0, fontSize: 14, color: 'var(--ink-muted)', lineHeight: 1.55 }}>
                Lampirkan PDF, Word, TXT, atau foto catatan. Jumlah soalnya bisa kamu tentukan sendiri atau disesuaikan otomatis dengan panjang materimu.
              </p>
            </div>

            <div className="clay-card-soft" style={{ padding: 26, textAlign: 'center', background: '#F4FAF0', border: '2px solid #C6DFAF' }}>
              <div style={{ display: 'flex', justifyContent: 'center', marginBottom: 14 }}>
                <ClayMatrixIcon size={80} />
              </div>
              <h3 className="font-display" style={{ fontSize: 21, margin: '0 0 8px' }}>
                Pembahasan Tiap Nomor
              </h3>
              <p style={{ margin: 0, fontSize: 14, color: 'var(--ink-muted)', lineHeight: 1.55 }}>
                Klik nomor soal mana saja di akhir kuis untuk melihat kenapa pilihanmu salah, apa yang benar, dan alasannya.
              </p>
            </div>

            <div className="clay-card-soft" style={{ padding: 26, textAlign: 'center', background: '#F1F8FD', border: '2px solid #BDDFEF' }}>
              <div style={{ display: 'flex', justifyContent: 'center', marginBottom: 14 }}>
                <ClayChartIcon size={80} />
              </div>
              <h3 className="font-display" style={{ fontSize: 21, margin: '0 0 8px' }}>
                Tes Ulang Diacak
              </h3>
              <p style={{ margin: 0, fontSize: 14, color: 'var(--ink-muted)', lineHeight: 1.55 }}>
                Skor tampil jelas per 100. Ulangi kuis dengan soal & opsi teracak sampai seluruh materi benar-benar kamu kuasai.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Band 3: Soft Sky Story Band — Kenapa Rubah? & Makna Nama Trio Adeptia */}
      <section id="fiko" className="story-band">
        <div className="hero-wrap">
          <div style={{ textAlign: 'center', marginBottom: 30 }}>
            <div
              style={{
                display: 'inline-block',
                padding: '5px 14px',
                borderRadius: 999,
                background: '#FCE68A',
                border: '2px solid #4A3531',
                fontSize: 12,
                fontWeight: 800,
                color: '#4A3531',
                marginBottom: 10,
              }}
            >
              CERITA & FILOSOFI MASKOT
            </div>
            <h2 className="font-display" style={{ fontSize: 34, margin: '0 0 10px', color: '#2C3454' }}>
              Kenali 5 Karakter Unik Tim Noet
            </h2>
            <p style={{ margin: '0 auto', maxWidth: 640, fontSize: 15, color: '#3F4B6E', fontWeight: 500, lineHeight: 1.6 }}>
              Masing-masing punya bentuk dan peran berbeda untuk menemani belajarmu di <strong>Noet</strong>.
            </p>
          </div>

          {/* 5 Unique Characters Showcase */}
          <div style={{ background: '#FFFFFF', border: '2px solid #4A3531', borderRadius: 26, padding: 24, marginBottom: 30 }}>
            <div className="font-display" style={{ fontSize: 20, fontWeight: 700, textAlign: 'center', marginBottom: 16, color: '#2C3454' }}>
              5 Karakter Campuran & Unik
            </div>
            <div className="states-grid">
              {expressions.map((ex) => (
                <div key={ex.label} style={{ textAlign: 'center', padding: 10, borderRadius: 18, background: '#FFFBF4', border: '1.5px solid #E5DFD2' }}>
                  <div style={{ display: 'flex', justifyContent: 'center', marginBottom: 6 }}>
                    <QuboAvatar variant={ex.variant} mood={ex.mood} size={60} />
                  </div>
                  <div className="font-display" style={{ fontSize: 15, fontWeight: 700, color: '#2C3454' }}>{ex.label}</div>
                  <div style={{ fontSize: 11.5, color: 'var(--ink-muted)', lineHeight: 1.35, marginTop: 2 }}>{ex.desc}</div>
                </div>
              ))}
            </div>
          </div>

          {/* 4 Squad Levels */}
          <div id="squad">
            <h3 className="font-display" style={{ fontSize: 24, textAlign: 'center', margin: '0 0 16px', color: '#2C3454' }}>
              Squad Pendamping Level Belajarmu
            </h3>
            <div className="squad-grid">
              {[
                { v: 'mudah' as const, mood: 'happy' as FikoMood, name: 'Tiko', level: 'Level Mudah', bg: '#EFF8E9', desc: 'Telinga lebar yang fokus mendengarkan fondasi konsep.' },
                { v: 'sedang' as const, mood: 'think' as FikoMood, name: 'Buka', level: 'Level Sedang', bg: '#FFF1E4', desc: 'Topi menara berhati yang menyemangati latihanmu.' },
                { v: 'sulit' as const, mood: 'work' as FikoMood, name: 'Zapi', level: 'Level Sulit', bg: '#FEF9DF', desc: 'Bintang spark untuk tantangan penalaran mendalam.' },
                { v: 'master' as const, mood: 'trophy' as FikoMood, name: 'Fiko', level: 'Pembahasan', bg: '#EEF1FA', desc: 'Rubah cerdik yang membedah alasan benar & salah.' },
              ].map((m) => (
                <div
                  key={m.name}
                  style={{
                    background: m.bg,
                    border: '2px solid #4A3531',
                    borderRadius: 22,
                    padding: 18,
                    textAlign: 'center',
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'center', marginBottom: 8 }}>
                    <QuboAvatar variant={m.v} mood={m.mood} size={64} />
                  </div>
                  <div className="font-display" style={{ fontSize: 18, fontWeight: 700, color: '#2C3454' }}>{m.name}</div>
                  <div style={{ fontSize: 11, fontWeight: 800, textTransform: 'uppercase', letterSpacing: '0.05em', color: '#5D657A', marginBottom: 5 }}>
                    {m.level}
                  </div>
                  <p style={{ margin: 0, fontSize: 12.5, lineHeight: 1.45, color: '#4B556B' }}>{m.desc}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* Signature Indigo Footer (inspired by Nongnoi Pikkumi bottom band!) */}
      <footer className="indigo-footer">
        <div
          className="hero-wrap"
          style={{
            display: 'flex',
            flexWrap: 'wrap',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: 20,
          }}
        >
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              <QuboAvatar variant="qubo" mood="happy" size={36} />
              <span className="font-display" style={{ fontSize: 27, fontWeight: 700, color: '#FFFFFF' }}>
                Noet
              </span>
            </div>
            <p style={{ margin: '6px 0 0', fontSize: 13.5, color: '#DCE4FA', fontWeight: 500 }}>
              Langkah kecil setiap hari bersama Moni, Fiko, Zapi, Buka & Tiko.
            </p>
          </div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 20, fontWeight: 700, fontSize: 13.5 }}>
            <a href="#fitur" style={{ color: '#FFFFFF', textDecoration: 'none' }}>Fitur</a>
            <a href="#fiko" style={{ color: '#FFFFFF', textDecoration: 'none' }}>Maskot</a>
            <a href="#squad" style={{ color: '#FFFFFF', textDecoration: 'none' }}>Level Belajar</a>
            <button
              onClick={() => onOpenAuth('login')}
              style={{ background: 'none', border: 'none', color: '#FCE68A', fontWeight: 800, cursor: 'pointer', fontSize: 13.5 }}
            >
              Masuk
            </button>
          </div>
        </div>
      </footer>
    </div>
  );
};
