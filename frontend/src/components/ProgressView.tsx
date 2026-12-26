import React from 'react';
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  BarChart,
  Bar,
  Cell,
} from 'recharts';
import { Target, Award, Flame, BookMarked, Play, RefreshCw } from 'lucide-react';
import { ProgressResponse, TopicInfo } from '../lib/api';
import { NoetAvatar } from './NoetMascot';

interface Props {
  progress: ProgressResponse | null;
  topics: TopicInfo[];
  loading: boolean;
  onRefresh: () => void;
  onPracticeTopic: (topicTitle: string) => void;
}

function heatStyle(acc: number | null): React.CSSProperties {
  if (acc === null) return { background: '#f2ece2', color: '#8f8699' };
  if (acc >= 0.8) return { background: '#dcfce7', color: '#166534' };
  if (acc >= 0.55) return { background: '#fef9c3', color: '#854d0e' };
  return { background: '#ffedd5', color: '#9a3412' };
}

export const ProgressView: React.FC<Props> = ({ progress, topics, loading, onRefresh, onPracticeTopic }) => {
  const labelOf = (title: string) => topics.find((t) => t.title === title)?.topic_label || title.replace(/_/g, ' ');

  if (loading && !progress) {
    return (
      <div style={{ padding: 48, textAlign: 'center', color: 'var(--ink-muted)' }}>
        Memuat Personalization Matrix...
      </div>
    );
  }

  const summary = progress?.summary;
  const matrix = progress?.personalization_matrix || [];
  const trendData = (progress?.trend || []).map((t) => ({
    step: `#${t.step}`,
    theta: Number(t.theta_after.toFixed(2)),
    skor: Math.round(t.score_combined * 100),
    topik: labelOf(t.topic),
  }));

  const diffChart = (progress?.difficulty_breakdown || []).map((d) => ({
    name: d.difficulty.charAt(0).toUpperCase() + d.difficulty.slice(1),
    akurasi: d.total ? Math.round((d.correct / d.total) * 100) : 0,
    total: d.total,
    color: d.difficulty === 'mudah' ? '#8FC46A' : d.difficulty === 'sedang' ? '#69B7E3' : '#E97E33',
  }));

  return (
    <div style={{ flex: 1, overflowY: 'auto', padding: 24 }}>
      <div style={{ maxWidth: 1040, margin: '0 auto', display: 'flex', flexDirection: 'column', gap: 22 }}>
        {/* Header */}
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
            <NoetAvatar variant="master" size={58} />
            <div>
              <h2 className="font-display" style={{ fontSize: 28, margin: 0 }}>
                Perkembangan & Personalization Matrix
              </h2>
              <p style={{ margin: 0, fontSize: 13.5, color: 'var(--ink-muted)' }}>
                Ringkasan materi yang sudah kamu pelajari beserta penyesuaian level otomatis di Noet.
              </p>
            </div>
          </div>
          <button className="clay-btn clay-btn-ghost" style={{ padding: '8px 15px', fontSize: 13 }} onClick={onRefresh}>
            <RefreshCw size={14} /> Muat Ulang
          </button>
        </div>

        {/* KPI Cards */}
        <div className="kpi-grid">
          <div className="clay-card" style={{ padding: 18 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: 'var(--violet)', fontSize: 12.5, fontWeight: 700 }}>
              <BookMarked size={16} /> Materi Dipelajari
            </div>
            <div className="font-display" style={{ fontSize: 30, marginTop: 6 }}>
              {summary?.topics_studied || 0}
            </div>
            <div style={{ fontSize: 12, color: 'var(--ink-muted)' }}>
              {summary?.sessions_count || 0} sesi percakapan
            </div>
          </div>

          <div className="clay-card" style={{ padding: 18 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: 'var(--orange)', fontSize: 12.5, fontWeight: 700 }}>
              <Target size={16} /> Akurasi Keseluruhan
            </div>
            <div className="font-display" style={{ fontSize: 30, marginTop: 6 }}>
              {((summary?.overall_accuracy || 0) * 100).toFixed(1)}%
            </div>
            <div style={{ fontSize: 12, color: 'var(--ink-muted)' }}>
              {summary?.total_correct || 0} benar dari {summary?.total_attempts || 0} soal
            </div>
          </div>

          <div className="clay-card" style={{ padding: 18 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: '#15803d', fontSize: 12.5, fontWeight: 700 }}>
              <Flame size={16} /> Skor Kemampuan (θ)
            </div>
            <div className="font-display" style={{ fontSize: 30, marginTop: 6 }}>
              {(summary?.avg_theta || 0) >= 0 ? '+' : ''}
              {(summary?.avg_theta || 0).toFixed(2)}
            </div>
            <div style={{ fontSize: 12, color: 'var(--ink-muted)' }}>
              Status: {summary?.current_level_label || 'Pemula'}
            </div>
          </div>

          <div className="clay-card" style={{ padding: 18 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: '#2563eb', fontSize: 12.5, fontWeight: 700 }}>
              <Award size={16} /> Topik Dikuasai
            </div>
            <div className="font-display" style={{ fontSize: 30, marginTop: 6 }}>
              {summary?.mastered_topics || 0}
            </div>
            <div style={{ fontSize: 12, color: 'var(--ink-muted)' }}>
              Mastery score ≥ 75%
            </div>
          </div>
        </div>

        {/* Empty state */}
        {matrix.length === 0 ? (
          <div className="clay-card" style={{ padding: 40, textAlign: 'center' }}>
            <NoetAvatar variant="mudah" size={74} />
            <h3 className="font-display" style={{ fontSize: 22, margin: '12px 0 6px' }}>
              Belum ada data latihan
            </h3>
            <p style={{ margin: '0 auto 18px', maxWidth: 420, fontSize: 14, color: 'var(--ink-muted)' }}>
              Jawab minimal 1 soal di tab Chat bersama Noet untuk mulai membangun grafik dan tabel perkembangan belajarmu.
            </p>
            <button
              className="clay-btn clay-btn-orange"
              style={{ padding: '11px 22px', fontSize: 14 }}
              onClick={() => onPracticeTopic(topics[0]?.title || 'Oxygen')}
            >
              <Play size={15} /> Mulai Soal Pertama
            </button>
          </div>
        ) : (
          <>
            {/* Charts Row */}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: 18 }}>
              <div className="clay-card" style={{ padding: 20 }}>
                <h3 className="font-display" style={{ fontSize: 18, margin: '0 0 12px' }}>
                  Kurva Adaptasi Kemampuan (θ) Real-Time
                </h3>
                <div style={{ width: '100%', height: 230 }}>
                  <ResponsiveContainer>
                    <LineChart data={trendData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#efe7da" />
                      <XAxis dataKey="step" fontSize={12} />
                      <YAxis domain={[-2.2, 2.2]} fontSize={12} />
                      <Tooltip
                        contentStyle={{ borderRadius: 14, border: '1.5px solid #efe7da' }}
                      />
                      <Line type="monotone" dataKey="theta" name="Skor θ" stroke="#3B4D9B" strokeWidth={3} dot={{ r: 4, fill: '#E97E33' }} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="clay-card" style={{ padding: 20 }}>
                <h3 className="font-display" style={{ fontSize: 18, margin: '0 0 12px' }}>
                  Akurasi per Tingkat Kesulitan
                </h3>
                <div style={{ width: '100%', height: 230 }}>
                  <ResponsiveContainer>
                    <BarChart data={diffChart}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#efe7da" />
                      <XAxis dataKey="name" fontSize={12} />
                      <YAxis domain={[0, 100]} unit="%" fontSize={12} />
                      <Tooltip
                        contentStyle={{ borderRadius: 14, border: '1.5px solid #efe7da' }}
                      />
                      <Bar dataKey="akurasi" name="Akurasi (%)" radius={[12, 12, 4, 4]}>
                        {diffChart.map((entry, idx) => (
                          <Cell key={idx} fill={entry.color} stroke="#1e1b24" strokeWidth={0.7} />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>

            {/* Personalization Matrix Heatmap Table */}
            <div className="clay-card" style={{ padding: 22, overflowX: 'auto' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10, flexWrap: 'wrap', gap: 8 }}>
                <div>
                  <h3 className="font-display" style={{ fontSize: 20, margin: 0 }}>
                    Personalization Matrix (Topik × Kesulitan)
                  </h3>
                  <div style={{ fontSize: 12.5, color: 'var(--ink-muted)' }}>
                    Heatmap penguasaan aktual di setiap topik & rekomendasi level soal berikutnya.
                  </div>
                </div>
              </div>

              <table className="matrix-table">
                <thead>
                  <tr>
                    <th>Materi</th>
                    <th>Level Saat Ini</th>
                    <th>Skor θ</th>
                    <th>Mudah</th>
                    <th>Sedang</th>
                    <th>Sulit</th>
                    <th>Mastery</th>
                    <th>Aksi</th>
                  </tr>
                </thead>
                <tbody>
                  {matrix.map((row) => (
                    <tr key={row.topic}>
                      <td>
                        <div style={{ fontWeight: 700 }}>{labelOf(row.topic)}</div>
                        <div style={{ fontSize: 11.5, color: 'var(--ink-muted)' }}>
                          {row.attempts} soal · {row.status_label}
                        </div>
                      </td>
                      <td>
                        <span className={`diff-pill diff-${row.current_difficulty}`}>
                          <NoetAvatar variant={row.current_difficulty} size={18} />
                          {row.current_difficulty.charAt(0).toUpperCase() + row.current_difficulty.slice(1)}
                        </span>
                      </td>
                      <td style={{ fontWeight: 800, color: row.ability_theta >= 0 ? '#5b21b6' : '#9a3412' }}>
                        {row.ability_theta >= 0 ? '+' : ''}
                        {row.ability_theta.toFixed(2)}
                      </td>
                      <td>
                        <span className="heat-cell" style={heatStyle(row.easy_accuracy)}>
                          {row.easy_accuracy === null ? '—' : `${Math.round(row.easy_accuracy * 100)}%`}
                        </span>
                      </td>
                      <td>
                        <span className="heat-cell" style={heatStyle(row.medium_accuracy)}>
                          {row.medium_accuracy === null ? '—' : `${Math.round(row.medium_accuracy * 100)}%`}
                        </span>
                      </td>
                      <td>
                        <span className="heat-cell" style={heatStyle(row.hard_accuracy)}>
                          {row.hard_accuracy === null ? '—' : `${Math.round(row.hard_accuracy * 100)}%`}
                        </span>
                      </td>
                      <td>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                          <div style={{ width: 68, height: 8, borderRadius: 999, background: '#efe7da', overflow: 'hidden' }}>
                            <div
                              style={{
                                width: `${Math.round(row.mastery_score * 100)}%`,
                                height: '100%',
                                background: row.mastery_score >= 0.7 ? '#22c55e' : row.mastery_score >= 0.4 ? '#facc15' : '#f96320',
                                borderRadius: 999,
                              }}
                            />
                          </div>
                          <span style={{ fontSize: 12, fontWeight: 800 }}>
                            {Math.round(row.mastery_score * 100)}%
                          </span>
                        </div>
                      </td>
                      <td>
                        <button
                          className="clay-btn clay-btn-violet"
                          style={{ padding: '6px 12px', fontSize: 12 }}
                          onClick={() => onPracticeTopic(row.topic)}
                        >
                          Latihan
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Recommendations */}
            {(progress?.recommendations?.review_topics?.length || 0) > 0 && (
              <div className="clay-card-soft" style={{ padding: 20 }}>
                <h3 className="font-display" style={{ fontSize: 18, margin: '0 0 8px' }}>
                  Rekomendasi Noet untuk Kamu
                </h3>
                <p style={{ margin: '0 0 12px', fontSize: 13.5, color: 'var(--ink-muted)' }}>
                  Topik berikut masih bisa ditingkatkan skor penguasaannya:
                </p>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
                  {progress!.recommendations.review_topics.map((t) => (
                    <button
                      key={t}
                      className="clay-btn clay-btn-orange"
                      style={{ padding: '7px 14px', fontSize: 13 }}
                      onClick={() => onPracticeTopic(t)}
                    >
                      Ulangi {labelOf(t)}
                    </button>
                  ))}
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
};
