import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  CheckCircle2,
  XCircle,
  ArrowRight,
  ArrowLeft,
  Search,
  Loader2,
  Paperclip,
  Shuffle,
  Trophy,
  FileText,
  Sparkles,
  Lightbulb,
  X,
} from 'lucide-react';
import { apiFetch, apiUpload, ChatMessage, ChatSession, QuizExplanation, QuizRun, TopicInfo } from '../lib/api';
import { cleanDash, formatInline, formatRichText } from '../lib/textFormat';
import { detectPendingAction, LiveStatusCard } from './LiveStatusCard';
import { NoetAvatar } from './NoetMascot';

interface Props {
  userName?: string;
  session: ChatSession | null;
  messages: ChatMessage[];
  topics: TopicInfo[];
  quizRuns: QuizRun[];
  activeQuizRun: QuizRun | null;
  onRefreshSession: (sid: number) => Promise<void>;
  onUpdateQuizRun: (run: QuizRun | null) => void;
  onNewChat: () => void;
  onNewChatWithPrompt: (prompt: string) => Promise<void>;
  onUploadFileCreateSession: (file: File, instruction?: string) => Promise<void>;
  onStartTopic: (topic: TopicInfo) => Promise<void>;
  onAfterAnswer: () => void;
  pendingPrompt?: string | null;
  onConsumePendingPrompt?: () => void;
}

/** Quizizz-style 10-question Multiple-Choice Player (NO hints, NO essay, +1 per right, score /100, retake shuffled!) */
const QuizizzBoard: React.FC<{
  run: QuizRun;
  onRunChange: (next: QuizRun) => void;
  onRetake: (runId: number) => Promise<void>;
  onSwitchTopic: () => void;
  onAfterAnswer: () => void;
}> = ({ run, onRunChange, onRetake, onSwitchTopic, onAfterAnswer }) => {
  const [submitting, setSubmitting] = useState(false);
  const [retaking, setRetaking] = useState(false);
  const [expandedIdx, setExpandedIdx] = useState<number | null>(null);
  const [loadingExpIdx, setLoadingExpIdx] = useState<number | null>(null);
  const [explanations, setExplanations] = useState<Record<number, QuizExplanation>>({});
  const [expError, setExpError] = useState<string>('');
  const [feedback, setFeedback] = useState<{
    selected: string;
    correct: string;
    isCorrect: boolean;
    nextRun: QuizRun;
  } | null>(null);
  const [displayIdx, setDisplayIdx] = useState(run.current_index);
  const qStartRef = useRef(Date.now());

  // Sync displayIdx & cached explanations when switching to a brand new run or round
  useEffect(() => {
    setFeedback(null);
    setDisplayIdx(run.current_index);
    setExpandedIdx(null);
    setExpError('');
    const preloaded: Record<number, QuizExplanation> = {};
    (run.answers || []).forEach((a, i) => {
      if (a.explanation_detail) preloaded[i] = a.explanation_detail;
    });
    setExplanations(preloaded);
    qStartRef.current = Date.now();
  }, [run.id]);

  // Close pop-up with Escape key
  useEffect(() => {
    if (expandedIdx === null) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setExpandedIdx(null);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [expandedIdx]);

  const openExplainPopup = async (idx: number) => {
    if (idx < 0 || idx >= (run.answers || []).length) return;
    setExpandedIdx(idx);
    setExpError('');
    if (explanations[idx]) return;
    setLoadingExpIdx(idx);
    try {
      const res = await apiFetch<{ explanation: QuizExplanation }>(`/api/quiz-run/${run.id}/explain`, {
        method: 'POST',
        body: JSON.stringify({ index: idx }),
      });
      setExplanations((prev) => ({ ...prev, [idx]: res.explanation }));
    } catch (err: any) {
      setExpError(err.message || 'Gagal memuat pembahasan.');
    } finally {
      setLoadingExpIdx(null);
    }
  };

  // Finished Summary Card (Storybook Score + Tactile Tile Grid + Pop-Up Pembahasan!)
  if (run.status === 'finished' && !feedback) {
    const score = run.score_100;
    const wrong = Math.max(0, run.total_questions - run.correct_count);
    const toneColor = score >= 80 ? '#26541f' : score >= 50 ? '#8a4b08' : '#8a231c';
    const toneBg = score >= 80 ? '#eff8e9' : score >= 50 ? '#fef9df' : '#fdeeee';
    const toneShadow = score >= 80 ? '#5fa352' : score >= 50 ? '#f4c443' : '#eb645a';
    const mascotVar = score >= 80 ? 'master' : score >= 50 ? 'sedang' : 'sulit';
    const mascotMood = score >= 80 ? 'trophy' : score >= 50 ? 'happy' : 'encourage';
    const title =
      score >= 80 ? 'Mantap banget!' : score >= 50 ? 'Lumayan, dikit lagi!' : 'Yuk coba lagi!';
    const popupAns = expandedIdx !== null ? run.answers[expandedIdx] : null;
    const popupExp = expandedIdx !== null ? explanations[expandedIdx] : null;
    const popupLoading = expandedIdx !== null && loadingExpIdx === expandedIdx;

    return (
      <>
        <div
          className="animate-pop"
          style={{
            background: '#ffffff',
            border: '2.5px solid #4A3531',
            borderRadius: 30,
            boxShadow: '0 8px 0 rgba(59, 77, 155, 0.14), 0 20px 44px -20px rgba(44, 52, 84, 0.22)',
            padding: 28,
            textAlign: 'center',
          }}
        >
          <div className="animate-float" style={{ display: 'inline-block', marginBottom: 6 }}>
            <NoetAvatar variant={mascotVar} mood={mascotMood} size={86} />
          </div>
          <div
            style={{
              display: 'inline-block',
              fontSize: 11.5,
              fontWeight: 800,
              color: '#3B4D9B',
              background: '#eef1fa',
              border: '1.5px solid #4A3531',
              borderRadius: 999,
              padding: '4px 14px',
              textTransform: 'uppercase',
              letterSpacing: '0.06em',
              marginBottom: 8,
            }}
          >
            Hasil Kuis · {run.topic_label} · Tes #{run.round_number}
          </div>
          <h2 className="font-display" style={{ fontSize: 32, margin: '2px 0 14px', color: '#2C3454' }}>
            {title}
          </h2>

          {/* Tactile Pop-Out Score Badge */}
          <div
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 12,
              padding: '15px 34px',
              borderRadius: 28,
              background: toneBg,
              color: toneColor,
              border: '2.5px solid #4A3531',
              boxShadow: `0 6px 0 ${toneShadow}`,
              marginBottom: 20,
            }}
          >
            <Trophy size={30} />
            <span className="font-display" style={{ fontSize: 46, lineHeight: 1 }}>
              {score}
            </span>
            <span style={{ fontSize: 20, fontWeight: 800, opacity: 0.72 }}>/ 100</span>
          </div>

          <div style={{ display: 'flex', justifyContent: 'center', gap: 12, marginBottom: 22, flexWrap: 'wrap' }}>
            <span className="diff-pill diff-mudah" style={{ fontSize: 13.5, padding: '6px 16px', border: '1.8px solid #4A3531' }}>
              <CheckCircle2 size={15} /> {run.correct_count} Benar (+{run.correct_count})
            </span>
            <span className="diff-pill diff-sulit" style={{ fontSize: 13.5, padding: '6px 16px', border: '1.8px solid #4A3531' }}>
              <XCircle size={15} /> {wrong} Salah
            </span>
          </div>

          <div style={{ display: 'flex', justifyContent: 'center', gap: 10, flexWrap: 'wrap', marginBottom: 24 }}>
            <button
              type="button"
              disabled={retaking}
              onClick={async () => {
                setRetaking(true);
                try {
                  await onRetake(run.id);
                } finally {
                  setRetaking(false);
                }
              }}
              className="clay-btn clay-btn-orange"
              style={{ padding: '12px 24px', fontSize: 14.5, border: '2px solid #4A3531', boxShadow: '0 4px 0 #4A3531' }}
            >
              {retaking ? <Loader2 size={16} className="animate-spin" /> : <Shuffle size={16} />}
              Tes Lagi (Diacak)
            </button>
            <button
              type="button"
              onClick={onSwitchTopic}
              className="clay-btn clay-btn-ghost"
              style={{ padding: '12px 20px', fontSize: 14, border: '2px solid #4A3531', boxShadow: '0 4px 0 #cbd9ea' }}
            >
              Ganti Materi
            </button>
          </div>

          {/* Interactive Pop-Up Review Section */}
          <div
            style={{
              background: '#fffbf4',
              border: '2px solid #4A3531',
              borderRadius: 24,
              padding: 20,
              textAlign: 'left',
            }}
          >
            <div style={{ textAlign: 'center', marginBottom: 14 }}>
              <div className="font-display" style={{ fontSize: 19, color: '#2C3454' }}>
                Pilih Nomor untuk Pembahasan
              </div>
              <div style={{ fontSize: 12.5, color: 'var(--ink-muted)', marginTop: 2 }}>
                Klik nomor atau kartu di bawah untuk membuka pop-up penjelasan lengkapnya.
              </div>
            </div>

            {/* Tactile Number Tiles */}
            <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'center', gap: 10, marginBottom: 18 }}>
              {run.answers.map((a, idx) => (
                <button
                  key={a.number}
                  type="button"
                  onClick={() => openExplainPopup(idx)}
                  className={`review-tile ${a.is_correct ? 'correct' : 'wrong'}`}
                  title={`Lihat pembahasan soal ${a.number}`}
                >
                  <span>{a.number}</span>
                  <span style={{ fontSize: 10.5, fontFamily: 'var(--font-body)', fontWeight: 800 }}>
                    {a.is_correct ? '✓ Benar' : '✕ Salah'}
                  </span>
                </button>
              ))}
            </div>

            {/* Compact 2-Column Tactile Summary Cards */}
            <div className="review-summary-grid">
              {run.answers.map((a, idx) => (
                <button
                  key={`card-${a.number}`}
                  type="button"
                  onClick={() => openExplainPopup(idx)}
                  className={`review-card-item ${a.is_correct ? 'correct' : 'wrong'}`}
                >
                  <div style={{ display: 'flex', alignItems: 'flex-start', gap: 10, flex: 1, minWidth: 0 }}>
                    <span
                      style={{
                        width: 28,
                        height: 28,
                        borderRadius: 10,
                        background: a.is_correct ? '#5fa352' : '#eb645a',
                        color: '#fff',
                        display: 'inline-flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        fontSize: 13,
                        fontWeight: 800,
                        flexShrink: 0,
                      }}
                    >
                      {a.number}
                    </span>
                    <div style={{ flex: 1, minWidth: 0 }}>
                      <div
                        style={{
                          fontSize: 13,
                          fontWeight: 700,
                          color: '#2C3454',
                          lineHeight: 1.38,
                          display: '-webkit-box',
                          WebkitLineClamp: 2,
                          WebkitBoxOrient: 'vertical',
                          overflow: 'hidden',
                        }}
                      >
                        {formatInline(a.question)}
                      </div>
                      <div style={{ fontSize: 11.5, color: '#5D657A', marginTop: 4, fontWeight: 600 }}>
                        {a.is_correct ? 'Jawabanmu tepat' : `Jawaban benar: ${cleanDash(a.correct_answer)}`}
                      </div>
                    </div>
                  </div>
                  <span
                    style={{
                      fontSize: 11.5,
                      fontWeight: 800,
                      color: '#3B4D9B',
                      background: '#fff',
                      border: '1.5px solid #4A3531',
                      borderRadius: 999,
                      padding: '4px 10px',
                      flexShrink: 0,
                    }}
                  >
                    Bahas
                  </span>
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Spring-Animated Pop-Up Pembahasan Modal */}
        {expandedIdx !== null && popupAns && (
          <div className="explain-popup-backdrop" onClick={() => setExpandedIdx(null)}>
            <div className="explain-popup-card" onClick={(e) => e.stopPropagation()}>
              {/* Colored Header Banner */}
              <div
                style={{
                  background: popupAns.is_correct ? '#eff8e9' : '#fff1e4',
                  borderBottom: '2px solid #4A3531',
                  padding: '18px 22px',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: 12,
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                  <NoetAvatar variant={popupAns.is_correct ? 'master' : 'sedang'} size={48} />
                  <div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                      <span
                        style={{
                          fontSize: 11.5,
                          fontWeight: 800,
                          background: '#3B4D9B',
                          color: '#fff',
                          borderRadius: 999,
                          padding: '3px 10px',
                        }}
                      >
                        Soal {popupAns.number} / {run.total_questions}
                      </span>
                      <span
                        style={{
                          fontSize: 11.5,
                          fontWeight: 800,
                          background: popupAns.is_correct ? '#5fa352' : '#eb645a',
                          color: '#fff',
                          borderRadius: 999,
                          padding: '3px 10px',
                        }}
                      >
                        {popupAns.is_correct ? '✓ Benar' : '✕ Kurang Tepat'}
                      </span>
                    </div>
                    <div className="font-display" style={{ fontSize: 18, color: '#2C3454', marginTop: 4 }}>
                      {popupAns.is_correct ? 'Mantap, jawabanmu pas!' : 'Yuk lihat pembahasannya!'}
                    </div>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => setExpandedIdx(null)}
                  aria-label="Tutup pop-up"
                  style={{
                    width: 36,
                    height: 36,
                    borderRadius: 999,
                    border: '2px solid #4A3531',
                    background: '#fff',
                    color: '#2C3454',
                    display: 'inline-flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    cursor: 'pointer',
                    flexShrink: 0,
                  }}
                >
                  <X size={18} />
                </button>
              </div>

              {/* Pop-Up Body */}
              <div style={{ padding: 22, display: 'flex', flexDirection: 'column', gap: 14 }}>
                {/* Question Bubble */}
                <div
                  className="font-display"
                  style={{
                    fontSize: 18.5,
                    lineHeight: 1.4,
                    color: '#2C3454',
                    background: '#fff',
                    border: '2px solid #dfe7f0',
                    borderRadius: 18,
                    padding: '13px 16px',
                  }}
                >
                  {formatInline(popupAns.question)}
                </div>

                {/* Answer Comparison Pills */}
                <div
                  style={{
                    display: 'grid',
                    gridTemplateColumns: popupAns.is_correct ? '1fr' : 'repeat(auto-fit, minmax(200px, 1fr))',
                    gap: 10,
                  }}
                >
                  <div
                    style={{
                      background: popupAns.is_correct ? '#eff8e9' : '#fdeeee',
                      border: `2px solid ${popupAns.is_correct ? '#5fa352' : '#eb645a'}`,
                      borderRadius: 16,
                      padding: '10px 14px',
                    }}
                  >
                    <div style={{ fontSize: 11, fontWeight: 800, color: popupAns.is_correct ? '#26541f' : '#8a231c', textTransform: 'uppercase' }}>
                      Jawabanmu
                    </div>
                    <div style={{ fontSize: 14, fontWeight: 700, color: '#2C3454', marginTop: 2 }}>
                      {formatInline(popupAns.selected)}
                    </div>
                  </div>

                  {!popupAns.is_correct && (
                    <div
                      style={{
                        background: '#eff8e9',
                        border: '2px solid #5fa352',
                        borderRadius: 16,
                        padding: '10px 14px',
                      }}
                    >
                      <div style={{ fontSize: 11, fontWeight: 800, color: '#26541f', textTransform: 'uppercase' }}>
                        Jawaban Benar
                      </div>
                      <div style={{ fontSize: 14, fontWeight: 700, color: '#26541f', marginTop: 2 }}>
                        {formatInline(popupAns.correct_answer)}
                      </div>
                    </div>
                  )}
                </div>

                {/* Rich Explanation Cards */}
                {popupLoading ? (
                  <div
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      gap: 10,
                      padding: '22px 16px',
                      background: '#fff',
                      border: '2px dashed #cbd9ea',
                      borderRadius: 18,
                      color: '#3B4D9B',
                      fontWeight: 700,
                      fontSize: 14,
                    }}
                  >
                    <Loader2 size={18} className="animate-spin" />
                    Sebentar ya, sedang menyiapkan pembahasan...
                  </div>
                ) : popupExp ? (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                    {!popupAns.is_correct && popupExp.why_wrong && (
                      <div
                        style={{
                          background: '#fff4ec',
                          border: '2px solid #f4b282',
                          borderRadius: 18,
                          padding: '12px 15px',
                          fontSize: 13.8,
                          lineHeight: 1.55,
                          color: '#2C3454',
                        }}
                      >
                        <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12, fontWeight: 800, color: '#b45309', marginBottom: 4 }}>
                          <XCircle size={15} /> Kenapa kurang tepat?
                        </div>
                        <div>{formatInline(popupExp.why_wrong)}</div>
                      </div>
                    )}

                    <div
                      style={{
                        background: '#eff8e9',
                        border: '2px solid #8fc46a',
                        borderRadius: 18,
                        padding: '12px 15px',
                        fontSize: 13.8,
                        lineHeight: 1.55,
                        color: '#2C3454',
                      }}
                    >
                      <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12, fontWeight: 800, color: '#26541f', marginBottom: 4 }}>
                        <CheckCircle2 size={15} /> Alasan jawaban yang benar
                      </div>
                      <div>{formatInline(popupExp.why_correct)}</div>
                    </div>

                    {popupExp.takeaway && (
                      <div
                        style={{
                          background: '#fef9df',
                          border: '2px solid #f4c443',
                          borderRadius: 18,
                          padding: '11px 15px',
                          fontSize: 13.5,
                          lineHeight: 1.5,
                          color: '#4A3531',
                        }}
                      >
                        <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12, fontWeight: 800, color: '#92400e', marginBottom: 3 }}>
                          <Lightbulb size={15} /> Inti yang perlu diingat
                        </div>
                        <div>{formatInline(popupExp.takeaway)}</div>
                      </div>
                    )}
                  </div>
                ) : (
                  <div style={{ color: '#9a3412', fontWeight: 600, fontSize: 13.5, padding: 12 }}>
                    {expError || 'Pembahasan belum tersedia.'}
                  </div>
                )}

                {/* Prev / Next Navigation Inside Pop-Up */}
                <div
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    gap: 10,
                    paddingTop: 6,
                    borderTop: '1.5px solid #ebe4d6',
                  }}
                >
                  <button
                    type="button"
                    disabled={expandedIdx <= 0}
                    onClick={() => openExplainPopup(expandedIdx - 1)}
                    className="clay-btn clay-btn-ghost"
                    style={{ padding: '9px 16px', fontSize: 13, border: '1.8px solid #4A3531' }}
                  >
                    <ArrowLeft size={15} /> Sebelumnya
                  </button>
                  <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5, fontSize: 12, fontWeight: 700, color: 'var(--ink-muted)' }}>
                    <Sparkles size={13} color="#E97E33" /> {expandedIdx + 1} / {run.answers.length}
                  </span>
                  <button
                    type="button"
                    disabled={expandedIdx >= run.answers.length - 1}
                    onClick={() => openExplainPopup(expandedIdx + 1)}
                    className="clay-btn clay-btn-ink"
                    style={{ padding: '9px 16px', fontSize: 13, border: '1.8px solid #4A3531' }}
                  >
                    Berikutnya <ArrowRight size={15} />
                  </button>
                </div>
              </div>
            </div>
          </div>
        )}
      </>
    );
  }

  // Active Question Card (1 of 10)
  const q = run.questions[displayIdx];
  if (!q) return null;

  const progressPct = Math.round(((feedback ? displayIdx + 1 : displayIdx) / Math.max(1, run.total_questions)) * 100);
  const shownScore = feedback ? feedback.nextRun.correct_count : run.correct_count;
  const isLast = displayIdx + 1 >= run.total_questions;

  const pickOption = async (opt: string) => {
    if (feedback || submitting) return;
    setSubmitting(true);
    try {
      const res = await apiFetch<{
        is_correct: boolean;
        correct_answer: string;
        active_quiz_run: QuizRun;
      }>(`/api/quiz-run/${run.id}/answer`, {
        method: 'POST',
        body: JSON.stringify({
          answer: opt,
          response_time_ms: Math.max(800, Date.now() - qStartRef.current),
        }),
      });
      setFeedback({
        selected: opt,
        correct: res.correct_answer,
        isCorrect: res.is_correct,
        nextRun: res.active_quiz_run,
      });
      onAfterAnswer();
    } finally {
      setSubmitting(false);
    }
  };

  const handleNext = () => {
    if (!feedback) return;
    const next = feedback.nextRun;
    setFeedback(null);
    setDisplayIdx(next.current_index);
    qStartRef.current = Date.now();
    onRunChange(next);
  };

  return (
    <div className="clay-card animate-pop" style={{ padding: 24 }}>
      {/* Quizizz Header: Soal X / 10 + Progress bar + Poin */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 10, marginBottom: 12, flexWrap: 'wrap' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <span
            style={{
              fontSize: 13,
              fontWeight: 800,
              padding: '5px 12px',
              borderRadius: 999,
              background: '#f1ecff',
              color: '#5b21b6',
            }}
          >
            Soal {displayIdx + 1} / {run.total_questions}
          </span>
          <span style={{ fontSize: 12.5, fontWeight: 700, color: 'var(--ink-muted)' }}>
            {run.topic_label}
          </span>
        </div>

        <span
          style={{
            fontSize: 13,
            fontWeight: 800,
            padding: '5px 13px',
            borderRadius: 999,
            background: '#ecfccb',
            color: '#2f6b11',
            border: '1px solid #c5f08f',
          }}
        >
          Skor: {shownScore}
        </span>
      </div>

      {/* Smooth Progress Bar */}
      <div style={{ width: '100%', height: 9, borderRadius: 999, background: '#e5edf7', overflow: 'hidden', marginBottom: 18 }}>
        <div
          style={{
            width: `${progressPct}%`,
            height: '100%',
            background: 'linear-gradient(90deg, #3B4D9B 0%, #69B7E3 55%, #E97E33 100%)',
            borderRadius: 999,
            transition: 'width 0.3s ease',
          }}
        />
      </div>

      {/* Question */}
      <div className="font-display" style={{ fontSize: 20, lineHeight: 1.38, marginBottom: 18, color: 'var(--ink)' }}>
        {formatInline(q.question)}
      </div>

      {/* 4 MCQ Options (NO Hint, NO Essay!) */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: 11 }}>
        {q.options.map((opt, idx) => {
          const letter = ['A', 'B', 'C', 'D'][idx] || String(idx + 1);
          const isPicked = feedback?.selected === opt;
          const isCorrectOpt = Boolean(feedback && opt.toLowerCase() === feedback.correct.toLowerCase());
          const isWrongPicked = Boolean(feedback && isPicked && !feedback.isCorrect);

          let cls = 'mcq-option';
          if (isCorrectOpt) cls += ' correct';
          else if (isWrongPicked) cls += ' wrong';

          return (
            <button
              key={idx}
              type="button"
              disabled={Boolean(feedback) || submitting}
              className={cls}
              style={{ padding: '14px 16px' }}
              onClick={() => pickOption(opt)}
            >
              <span
                style={{
                  width: 30,
                  height: 30,
                  borderRadius: 999,
                  background: isCorrectOpt ? '#65a30d' : isWrongPicked ? '#ea580c' : '#ede6d8',
                  color: isCorrectOpt || isWrongPicked ? '#fff' : '#3a3245',
                  display: 'inline-flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  fontSize: 13,
                  fontWeight: 800,
                  flexShrink: 0,
                }}
              >
                {isCorrectOpt ? <CheckCircle2 size={16} /> : isWrongPicked ? <XCircle size={16} /> : letter}
              </span>
              <span style={{ flex: 1, textAlign: 'left', lineHeight: 1.35 }}>{opt}</span>
            </button>
          );
        })}
      </div>

      {/* Compact Inline Feedback + Next Button */}
      {feedback && (
        <div
          style={{
            marginTop: 18,
            padding: '12px 16px',
            borderRadius: 16,
            background: feedback.isCorrect ? '#ecfccb' : '#ffedd5',
            border: `1.5px solid ${feedback.isCorrect ? '#bef264' : '#fdba74'}`,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            flexWrap: 'wrap',
            gap: 10,
          }}
        >
          <div style={{ fontSize: 14, fontWeight: 700, color: feedback.isCorrect ? '#2f6b11' : '#9a3412' }}>
            {feedback.isCorrect ? 'Benar! +1 poin' : `Kurang tepat. Jawaban yang benar: ${feedback.correct}`}
          </div>
          <button
            type="button"
            onClick={handleNext}
            className="clay-btn clay-btn-orange"
            style={{ padding: '9px 18px', fontSize: 13.5 }}
          >
            {isLast ? 'Lihat Nilai' : 'Lanjut'} <ArrowRight size={15} />
          </button>
        </div>
      )}
    </div>
  );
};

export const ChatWorkspace: React.FC<Props> = ({
  userName,
  session,
  messages,
  topics,
  quizRuns,
  activeQuizRun,
  onRefreshSession,
  onUpdateQuizRun,
  onNewChat,
  onNewChatWithPrompt,
  onUploadFileCreateSession,
  onStartTopic,
  onAfterAnswer,
  pendingPrompt,
  onConsumePendingPrompt,
}) => {
  const firstName = (userName || '').trim().split(/\s+/)[0] || '';
  const [input, setInput] = useState('');
  const [stagedFile, setStagedFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [retakingGlobal, setRetakingGlobal] = useState(false);
  const [pendingUserText, setPendingUserText] = useState<string | null>(null);
  const [pendingSteps, setPendingSteps] = useState<string[] | null>(null);
  const [pendingStepLabel, setPendingStepLabel] = useState<string>('');
  const [topicSearch, setTopicSearch] = useState('');
  const [error, setError] = useState('');
  const bottomRef = useRef<HTMLDivElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const runsById = useMemo(() => {
    const map = new Map<number, QuizRun>();
    (quizRuns || []).forEach((r) => map.set(r.id, r));
    if (activeQuizRun) map.set(activeQuizRun.id, activeQuizRun);
    return map;
  }, [quizRuns, activeQuizRun]);

  useEffect(() => {
    if (stagedFile && stagedFile.type.startsWith('image/')) {
      const url = URL.createObjectURL(stagedFile);
      setPreviewUrl(url);
      return () => URL.revokeObjectURL(url);
    }
    setPreviewUrl(null);
  }, [stagedFile]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages.length, quizRuns.length, sending, uploading, retakingGlobal, pendingUserText]);

  useEffect(() => {
    if (pendingPrompt && session) {
      setInput('');
      sendText(pendingPrompt);
      onConsumePendingPrompt?.();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pendingPrompt, session?.id]);

  const filteredTopics = useMemo(() => {
    const q = topicSearch.trim().toLowerCase();
    if (!q) return topics.slice(0, 12);
    return topics.filter((t) => t.topic_label.toLowerCase().includes(q) || t.title.toLowerCase().includes(q)).slice(0, 16);
  }, [topics, topicSearch]);

  // Stage file WITHOUT auto-sending — user clicks Send when ready (can add instructions too!)
  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    setError('');
    setStagedFile(file);
    setTimeout(() => inputRef.current?.focus(), 60);
  };

  const uploadStagedFile = async (file: File, instruction: string) => {
    setError('');
    setUploading(true);
    setPendingUserText(`📎 ${file.name}${instruction.trim() ? `\n${instruction.trim()}` : ''}`);
    setPendingStepLabel('Memproses file');
    setPendingSteps([
      `Mengunggah & membaca ${file.name}`,
      'Memahami konsep utama dari materi',
      'Menyusun soal pilihan ganda adaptif',
    ]);
    try {
      if (!session) {
        await onUploadFileCreateSession(file, instruction);
      } else {
        const fd = new FormData();
        fd.append('file', file);
        if (instruction.trim()) fd.append('instruction', instruction.trim());
        const res = await apiUpload<{ active_quiz_run: QuizRun }>(`/api/sessions/${session.id}/upload`, fd);
        onUpdateQuizRun(res.active_quiz_run);
        await onRefreshSession(session.id);
      }
    } catch (err: any) {
      setError(err.message || 'Gagal membaca file.');
    } finally {
      setUploading(false);
      setPendingUserText(null);
      setPendingSteps(null);
      setPendingStepLabel('');
    }
  };

  const sendText = async (textToSend: string) => {
    const clean = textToSend.trim();
    if (!clean || sending) return;
    setError('');
    setSending(true);
    setPendingUserText(clean);
    const pending = detectPendingAction(clean);
    if (pending) {
      setPendingStepLabel(pending.label);
      setPendingSteps(pending.steps);
    } else {
      setPendingSteps(null);
      setPendingStepLabel('');
    }
    try {
      if (!session) {
        await onNewChatWithPrompt(clean);
        return;
      }
      const res = await apiFetch<{ active_quiz_run?: QuizRun }>(`/api/sessions/${session.id}/chat`, {
        method: 'POST',
        body: JSON.stringify({ message: clean }),
      });
      if (res.active_quiz_run) onUpdateQuizRun(res.active_quiz_run);
      await onRefreshSession(session.id);
    } catch (err: any) {
      setError(err.message || 'Gagal mengirim pesan.');
    } finally {
      setSending(false);
      setPendingUserText(null);
      setPendingSteps(null);
      setPendingStepLabel('');
    }
  };

  const startTopicQuiz = async (topicTitle: string) => {
    if (sending) return;
    const found = topics.find((t) => t.title === topicTitle);
    setSending(true);
    setError('');
    setPendingStepLabel('Menyiapkan kuis');
    setPendingSteps([
      `Mengambil materi ${found?.topic_label || topicTitle.replace(/_/g, ' ')}`,
      'Menyesuaikan tingkat kesulitan & mengacak opsi',
    ]);
    try {
      if (!session) {
        if (found) await onStartTopic(found);
        else await onNewChatWithPrompt(topicTitle.replace(/_/g, ' '));
        return;
      }
      const res = await apiFetch<{ active_quiz_run: QuizRun }>('/api/quiz-run/start', {
        method: 'POST',
        body: JSON.stringify({ session_id: session.id, topic: topicTitle }),
      });
      onUpdateQuizRun(res.active_quiz_run);
      await onRefreshSession(session.id);
    } catch (err: any) {
      setError(err.message || 'Gagal membuat kuis.');
    } finally {
      setSending(false);
      setPendingSteps(null);
      setPendingStepLabel('');
    }
  };

  const handleRetake = async (runId: number) => {
    setRetakingGlobal(true);
    setPendingStepLabel('Menyiapkan tes ulang');
    setPendingSteps([
      'Menganalisis hasil & konsep yang masih keliru',
      'Membuat variasi soal baru dari materimu',
    ]);
    try {
      const res = await apiFetch<{ active_quiz_run: QuizRun }>(`/api/quiz-run/${runId}/retake`, {
        method: 'POST',
      });
      onUpdateQuizRun(res.active_quiz_run);
      if (session) await onRefreshSession(session.id);
    } finally {
      setRetakingGlobal(false);
      setPendingSteps(null);
      setPendingStepLabel('');
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (sending || uploading) return;
    const val = input.trim();
    if (stagedFile) {
      const f = stagedFile;
      setStagedFile(null);
      setInput('');
      uploadStagedFile(f, val);
      return;
    }
    if (!val) return;
    setInput('');
    sendText(val);
  };

  const renderedRunIds = new Set<number>();
  const showTopicPicker =
    runsById.size === 0 && !pendingUserText && !uploading && !sending && (!session || messages.length === 0);

  return (
    <>
      <input
        ref={fileInputRef}
        type="file"
        accept=".pdf,.docx,.txt,.md,.png,.jpg,.jpeg,.webp,.bmp"
        style={{ display: 'none' }}
        onChange={handleFileChange}
      />

      <div className="chat-scroll">
        <div className="chat-inner">
          {/* Natural Simple Topic / Upload Picker */}
          {showTopicPicker && (
            <div className="clay-card animate-pop" style={{ padding: 28, textAlign: 'center' }}>
              <div className="animate-float" style={{ display: 'inline-block', marginBottom: 8 }}>
                <NoetAvatar variant="noet" size={72} />
              </div>
              <h2 className="font-display" style={{ fontSize: 28, margin: '0 0 8px' }}>
                {firstName ? `Hai ${firstName}, mau belajar apa hari ini?` : 'Hai, mau belajar apa hari ini?'}
              </h2>
              <p style={{ margin: '0 auto 18px', maxWidth: 460, fontSize: 14, color: 'var(--ink-muted)', lineHeight: 1.55 }}>
                Lampirkan PDF, Word, TXT, atau foto catatanmu, lalu tulis perintahmu (contohnya jumlah soal atau bahasa). Soal baru dibuat setelah kamu tekan tombol kirim.
              </p>
              <button
                type="button"
                disabled={uploading}
                onClick={() => fileInputRef.current?.click()}
                className="clay-btn clay-btn-orange"
                style={{ padding: '12px 24px', fontSize: 14, marginBottom: 18 }}
              >
                {uploading ? <Loader2 size={16} className="animate-spin" /> : <Paperclip size={16} />}
                {uploading ? 'Membaca file...' : 'Lampirkan Materi'}
              </button>

              <div
                className="clay-input-pill"
                style={{ maxWidth: 340, margin: '0 auto 14px', padding: '6px 14px', display: 'flex', alignItems: 'center', gap: 8 }}
              >
                <Search size={15} color="#9c93a8" />
                <input
                  value={topicSearch}
                  onChange={(e) => setTopicSearch(e.target.value)}
                  placeholder="Atau cari topik..."
                  style={{ border: 'none', outline: 'none', background: 'transparent', flex: 1, fontSize: 13.5 }}
                />
              </div>

              <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'center', gap: 8 }}>
                {filteredTopics.map((t) => (
                  <button
                    key={t.title}
                    type="button"
                    className="clay-btn clay-btn-ghost"
                    style={{ padding: '7px 14px', fontSize: 13 }}
                    onClick={() => startTopicQuiz(t.title)}
                  >
                    {t.topic_label}
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Chat messages + Quiz boards anchored chronologically inline! */}
          {messages.map((m) => {
            if (m.msg_type === 'quiz' || m.msg_type === 'feedback') return null;
            const isUser = m.role === 'user';
            if (isUser) {
              return (
                <div key={m.id} className="msg-row user animate-pop">
                  <div className="msg-bubble-user" style={{ whiteSpace: 'pre-wrap' }}>{m.content}</div>
                </div>
              );
            }
            const linkedRunId = m.msg_type === 'quiz_run' ? m.metadata?.quiz_run_id : undefined;
            const linkedRun = linkedRunId && !renderedRunIds.has(linkedRunId) ? runsById.get(linkedRunId) : undefined;
            if (linkedRun) renderedRunIds.add(linkedRun.id);

            return (
              <React.Fragment key={m.id}>
                <div className="msg-row animate-pop">
                  <div style={{ paddingTop: 2 }}>
                    <NoetAvatar variant="noet" size={38} />
                  </div>
                  <div className="msg-bubble-bot">
                    <div style={{ fontSize: 14.5, lineHeight: 1.55, color: 'var(--ink)' }}>
                      {formatRichText(m.content)}
                    </div>
                    {m.metadata?.suggested_topics && m.metadata.suggested_topics.length > 0 && !activeQuizRun && (
                      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 7, marginTop: 10 }}>
                        {m.metadata.suggested_topics.map((tTitle) => {
                          const info = topics.find((t) => t.title === tTitle);
                          return (
                            <button
                              key={tTitle}
                              type="button"
                              className="clay-btn clay-btn-ghost"
                              style={{ padding: '6px 12px', fontSize: 12.5 }}
                              onClick={() => startTopicQuiz(tTitle)}
                            >
                              {info?.topic_label || tTitle.replace(/_/g, ' ')}
                            </button>
                          );
                        })}
                      </div>
                    )}
                  </div>
                </div>

                {linkedRun && (
                  <QuizizzBoard
                    key={`quiz-${linkedRun.id}`}
                    run={linkedRun}
                    onRunChange={onUpdateQuizRun}
                    onRetake={handleRetake}
                    onSwitchTopic={onNewChat}
                    onAfterAnswer={onAfterAnswer}
                  />
                )}
              </React.Fragment>
            );
          })}

          {/* Fallback only if a quiz run has no matching quiz_run message yet */}
          {activeQuizRun && !renderedRunIds.has(activeQuizRun.id) && (
            <QuizizzBoard
              run={activeQuizRun}
              onRunChange={onUpdateQuizRun}
              onRetake={handleRetake}
              onSwitchTopic={onNewChat}
              onAfterAnswer={onAfterAnswer}
            />
          )}

          {/* Optimistic user bubble while uploading / sending */}
          {pendingUserText && (
            <div className="msg-row user animate-pop">
              <div className="msg-bubble-user" style={{ whiteSpace: 'pre-wrap' }}>{pendingUserText}</div>
            </div>
          )}

          {/* Live step-by-step rendering indicator (or smooth typing dots for casual chat) */}
          {(uploading || sending || retakingGlobal) && (
            pendingSteps && pendingSteps.length > 0 ? (
              <LiveStatusCard steps={pendingSteps} activeLabel={pendingStepLabel} />
            ) : (
              <div className="msg-row animate-pop">
                <div style={{ paddingTop: 2 }}>
                  <NoetAvatar variant="noet" size={38} />
                </div>
                <div
                  className="msg-bubble-bot"
                  style={{
                    flex: 'none',
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: 10,
                    padding: '13px 18px',
                    color: 'var(--ink-muted)',
                    fontSize: 13.5,
                    fontWeight: 600,
                  }}
                >
                  <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
                    <span className="typing-dot" />
                    <span className="typing-dot" />
                    <span className="typing-dot" />
                  </span>
                  <span>Sebentar ya...</span>
                </div>
              </div>
            )
          )}

          {error && (
            <div style={{ padding: '10px 14px', borderRadius: 14, background: '#ffedd5', color: '#9a3412', fontSize: 13, fontWeight: 600 }}>
              {error}
            </div>
          )}
          <div ref={bottomRef} />
        </div>
      </div>

      {/* Gemini-style Unified Composer with Live File/Image Preview (NO auto-submit!) */}
      <div className="composer-bar">
        <div style={{ maxWidth: 820, margin: '0 auto' }}>
          <form
            onSubmit={handleSubmit}
            className="clay-input-pill"
            style={{
              borderRadius: stagedFile ? 24 : 999,
              padding: stagedFile ? '12px 12px 10px 14px' : '6px 7px 6px 10px',
              display: 'flex',
              flexDirection: 'column',
              gap: stagedFile ? 10 : 0,
            }}
          >
            {stagedFile && (
              <div style={{ display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
                {previewUrl ? (
                  <div style={{ position: 'relative', display: 'inline-block' }}>
                    <img
                      src={previewUrl}
                      alt={stagedFile.name}
                      style={{
                        width: 68,
                        height: 68,
                        objectFit: 'cover',
                        borderRadius: 16,
                        border: '2px solid #cbd9ea',
                        display: 'block',
                      }}
                    />
                    <button
                      type="button"
                      onClick={() => setStagedFile(null)}
                      aria-label="Hapus gambar"
                      style={{
                        position: 'absolute',
                        top: -6,
                        right: -6,
                        width: 22,
                        height: 22,
                        borderRadius: 999,
                        border: '1.5px solid #fff',
                        background: '#2c3454',
                        color: '#fff',
                        display: 'inline-flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        cursor: 'pointer',
                        padding: 0,
                      }}
                    >
                      <X size={12} />
                    </button>
                  </div>
                ) : (
                  <div
                    style={{
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: 9,
                      padding: '8px 12px',
                      borderRadius: 16,
                      background: '#eef1fa',
                      border: '1.5px solid #c9d5ee',
                      color: '#2c3454',
                      fontSize: 12.8,
                      fontWeight: 700,
                    }}
                  >
                    <FileText size={17} color="#3B4D9B" />
                    <span style={{ maxWidth: 260, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                      {stagedFile.name}
                    </span>
                    <span style={{ opacity: 0.65, fontWeight: 600, fontSize: 11.5 }}>
                      {Math.max(1, Math.round(stagedFile.size / 1024))} KB
                    </span>
                    <button
                      type="button"
                      onClick={() => setStagedFile(null)}
                      aria-label="Hapus file"
                      style={{
                        background: '#ffffff',
                        border: '1px solid #cbd9ea',
                        borderRadius: 999,
                        width: 20,
                        height: 20,
                        display: 'inline-flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        cursor: 'pointer',
                        color: '#3B4D9B',
                        padding: 0,
                      }}
                    >
                      <X size={12} />
                    </button>
                  </div>
                )}
                <span style={{ fontSize: 12, color: 'var(--ink-muted)', fontWeight: 600 }}>
                  {previewUrl ? `${stagedFile.name} · ` : ''}Siap dikirim setelah kamu tekan tombol panah.
                </span>
              </div>
            )}

            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <button
                type="button"
                disabled={uploading || sending}
                onClick={() => fileInputRef.current?.click()}
                title="Lampirkan PDF, Word, TXT, atau foto catatan"
                style={{
                  width: 38,
                  height: 38,
                  borderRadius: 999,
                  border: '1.5px solid #d5dfeb',
                  background: '#f5f2e9',
                  color: '#3B4D9B',
                  cursor: 'pointer',
                  display: 'inline-flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  flexShrink: 0,
                }}
              >
                {uploading ? <Loader2 size={17} className="animate-spin" /> : <Paperclip size={17} />}
              </button>
              <input
                ref={inputRef}
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder={
                  stagedFile
                    ? 'Tulis perintahmu (mis. "buatkan 5 soal bahasa Indonesia"), lalu kirim...'
                    : 'Tulis pesan, jumlah soal, ubah bahasa, atau lampirkan file...'
                }
                style={{
                  flex: 1,
                  border: 'none',
                  outline: 'none',
                  background: 'transparent',
                  fontSize: 14.5,
                  color: 'var(--ink)',
                  fontFamily: 'var(--font-body)',
                }}
              />
              <button
                type="submit"
                disabled={sending || uploading || (!input.trim() && !stagedFile)}
                className="clay-btn clay-btn-ink"
                style={{ width: 42, height: 42, padding: 0, flexShrink: 0 }}
                aria-label="Kirim"
              >
                {uploading ? <Loader2 size={17} className="animate-spin" /> : <ArrowRight size={19} strokeWidth={2.5} />}
              </button>
            </div>
          </form>
        </div>
      </div>
    </>
  );
};
