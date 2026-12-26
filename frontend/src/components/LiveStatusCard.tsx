import React, { useEffect, useState } from 'react';
import { CheckCircle2, Loader2 } from 'lucide-react';
import { QuboAvatar } from './QuboMascot';

export interface PendingAction {
  label: string;
  steps: string[];
}

/** Detect user intent client-side so live status steps match the actual request. */
export function detectPendingAction(txt: string): PendingAction | null {
  const low = txt.toLowerCase();
  const hasNegation = /\b(jangan|bukan|tidak|gak|ga|nggak|engga|stop|berhenti)\b/.test(low);
  const wantsQuizExplicit = /\b(soal|pertanyaan|kuis|quiz|latihan|ubah soal|ganti soal|jadikan)\b/.test(low);
  const wantsRetake =
    !hasNegation &&
    /(\b(tes|test|kuis|quiz|latihan|soal)\s*(lagi|ulang|ulangi|baru)\b|\b(tes ulang|test ulang|kuis ulang|quiz ulang|ulang kuis|ulang tes|ulangi kuis|ulangi tes|remedial|remidi|retake)\b)/.test(
      low
    );
  if (wantsRetake) {
    return {
      label: 'Menyiapkan tes ulang',
      steps: [
        'Mengecek hasil & konsep yang masih keliru',
        'Membuat sudut pandang pertanyaan baru',
        'Menyiapkan kartu kuis untukmu',
      ],
    };
  }

  const wantsTable = /\b(tabel|table|perbandingan|bandingkan|matriks)\b/.test(low);
  if (wantsTable && !wantsQuizExplicit) {
    return {
      label: 'Menyusun tabel',
      steps: [
        'Memahami konteks materi yang dibahas',
        'Menyusun tabel perbandingan yang rapi',
      ],
    };
  }

  const wantsExplain = /\b(jelasin|jelaskan|rangkum|rangkuman|ringkas|ringkasan|detail materi|isi materi|poin|contoh|terangkan|ajari|ajarin|maksud|pengertian)\b/.test(
    low
  );
  if (wantsExplain && !wantsQuizExplicit) {
    return {
      label: 'Menyiapkan penjelasan',
      steps: [
        'Memahami pertanyaan & isi materi',
        'Merangkai penjelasan yang mudah dipahami',
      ],
    };
  }

  const isLongPaste = txt.length >= 140;
  if (isLongPaste || (!hasNegation && wantsQuizExplicit)) {
    return {
      label: 'Menyusun latihan',
      steps: [
        'Memahami instruksi & konteks materi',
        'Menyusun soal pilihan ganda yang sesuai',
      ],
    };
  }

  return null;
}

/** Playful live step-by-step rendering card while reading files or generating responses. */
export const LiveStatusCard: React.FC<{ steps: string[]; activeLabel?: string }> = ({ steps, activeLabel }) => {
  const [stepIdx, setStepIdx] = useState(0);
  const stepsKey = steps.join('|');

  useEffect(() => {
    setStepIdx(0);
    if (steps.length <= 1) return;
    const t1 = window.setTimeout(() => setStepIdx(1), 1100);
    const t2 = steps.length >= 3 ? window.setTimeout(() => setStepIdx(2), 2600) : undefined;
    return () => {
      window.clearTimeout(t1);
      if (t2) window.clearTimeout(t2);
    };
  }, [stepsKey, steps.length]);

  return (
    <div className="msg-row animate-pop">
      <div style={{ paddingTop: 2 }}>
        <QuboAvatar variant="qubo" size={38} />
      </div>
      <div className="live-steps-card">
        {activeLabel && (
          <div style={{ fontSize: 11.5, fontWeight: 800, color: '#3B4D9B', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
            {activeLabel}
          </div>
        )}
        {steps.map((label, i) => {
          const isDone = i < stepIdx;
          const isActive = i === stepIdx;
          return (
            <div
              key={label}
              className="live-step-row"
              style={{
                opacity: isDone ? 0.65 : isActive ? 1 : 0.45,
                color: isActive ? '#2C3454' : isDone ? '#26541f' : '#656e87',
                fontWeight: isActive ? 700 : 600,
              }}
            >
              {isDone ? (
                <CheckCircle2 size={16} color="#5fa352" style={{ flexShrink: 0 }} />
              ) : isActive ? (
                <Loader2 size={16} className="animate-spin" color="#3B4D9B" style={{ flexShrink: 0 }} />
              ) : (
                <span
                  style={{
                    width: 14,
                    height: 14,
                    borderRadius: 999,
                    border: '2px solid #cbd9ea',
                    display: 'inline-block',
                    margin: '0 1px',
                    flexShrink: 0,
                  }}
                />
              )}
              <span>{label}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
};
