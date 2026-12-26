import React, { useCallback, useEffect, useState } from 'react';
import {
  Plus,
  MessageSquare,
  BarChart3,
  LogOut,
  Trash2,
  Menu,
  X,
} from 'lucide-react';
import {
  apiFetch,
  apiUpload,
  ChatMessage,
  ChatSession,
  getToken,
  ProgressResponse,
  QuizRun,
  setToken,
  TopicInfo,
  User,
} from './lib/api';
import { LandingPage } from './components/LandingPage';
import { AuthModal } from './components/AuthModal';
import { ChatWorkspace } from './components/ChatWorkspace';
import { ProgressView } from './components/ProgressView';
import { NoetAvatar } from './components/NoetMascot';

export default function App() {
  const [user, setUser] = useState<User | null>(null);
  const [authChecked, setAuthChecked] = useState(false);
  const [authModal, setAuthModal] = useState<'login' | 'register' | null>(null);
  const [queuedPrompt, setQueuedPrompt] = useState<string | null>(null);

  const [view, setView] = useState<'chat' | 'progress'>('chat');
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const [health, setHealth] = useState<{ modelReady: boolean; questions: number; topics: number }>({
    modelReady: false,
    questions: 0,
    topics: 0,
  });
  const [topics, setTopics] = useState<TopicInfo[]>([]);
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [activeSession, setActiveSession] = useState<ChatSession | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [quizRuns, setQuizRuns] = useState<QuizRun[]>([]);
  const [activeQuizRun, setActiveQuizRun] = useState<QuizRun | null>(null);
  const [progress, setProgress] = useState<ProgressResponse | null>(null);
  const [progressLoading, setProgressLoading] = useState(false);

  // Load public health & topic catalog
  useEffect(() => {
    apiFetch('/api/health')
      .then((h) =>
        setHealth({
          modelReady: Boolean(h.model_ready),
          questions: Number(h.bank_questions || 0),
          topics: Number(h.bank_topics || 0),
        })
      )
      .catch(() => {});
    apiFetch<{ topics: TopicInfo[] }>('/api/topics?limit=80')
      .then((r) => setTopics(r.topics || []))
      .catch(() => {});
  }, []);

  // Verify stored token
  useEffect(() => {
    const tok = getToken();
    if (!tok) {
      setAuthChecked(true);
      return;
    }
    apiFetch<{ user: User }>('/api/auth/me')
      .then((r) => setUser(r.user))
      .catch(() => setToken(null))
      .finally(() => setAuthChecked(true));
  }, []);

  const loadSessions = useCallback(async () => {
    const res = await apiFetch<{ sessions: ChatSession[] }>('/api/sessions');
    setSessions(res.sessions || []);
    return res.sessions || [];
  }, []);

  const loadSessionDetail = useCallback(async (sid: number) => {
    const res = await apiFetch<{
      session: ChatSession;
      messages: ChatMessage[];
      quiz_runs?: QuizRun[];
      active_quiz_run?: QuizRun | null;
    }>(`/api/sessions/${sid}`);
    setActiveSession(res.session);
    setMessages(res.messages || []);
    const runs = res.quiz_runs || (res.active_quiz_run ? [res.active_quiz_run] : []);
    setQuizRuns(runs);
    setActiveQuizRun(res.active_quiz_run || (runs.length ? runs[runs.length - 1] : null));
    await loadSessions();
  }, [loadSessions]);

  const handleUpdateQuizRun = useCallback((run: QuizRun | null) => {
    setActiveQuizRun(run);
    if (!run) return;
    setQuizRuns((prev) => {
      const idx = prev.findIndex((r) => r.id === run.id);
      if (idx === -1) return [...prev, run];
      const next = [...prev];
      next[idx] = run;
      return next;
    });
  }, []);

  const loadProgress = useCallback(async () => {
    setProgressLoading(true);
    try {
      const p = await apiFetch<ProgressResponse>('/api/progress');
      setProgress(p);
    } finally {
      setProgressLoading(false);
    }
  }, []);

  // When user logs in, hydrate sessions + progress
  useEffect(() => {
    if (!user) return;
    loadProgress().catch(() => {});
    loadSessions()
      .then(async (list) => {
        if (queuedPrompt) {
          const s = await apiFetch<{ session: ChatSession }>('/api/sessions', {
            method: 'POST',
            body: JSON.stringify({ title: 'Sesi Belajar Baru' }),
          });
          await loadSessionDetail(s.session.id);
          setView('chat');
        } else if (list.length > 0) {
          await loadSessionDetail(list[0].id);
        } else {
          setActiveSession(null);
          setMessages([]);
        }
      })
      .catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user?.id]);

  const handleNewChat = async () => {
    const res = await apiFetch<{ session: ChatSession }>('/api/sessions', {
      method: 'POST',
      body: JSON.stringify({ title: 'Sesi Belajar Baru' }),
    });
    setActiveSession(res.session);
    setMessages([]);
    setQuizRuns([]);
    setActiveQuizRun(null);
    setView('chat');
    setSidebarOpen(false);
    await loadSessions();
  };

  const handleUploadFileCreateSession = async (file: File, instruction?: string) => {
    const res = await apiFetch<{ session: ChatSession }>('/api/sessions', {
      method: 'POST',
      body: JSON.stringify({ title: `Kuis ${file.name}` }),
    });
    const fd = new FormData();
    fd.append('file', file);
    if (instruction && instruction.trim()) fd.append('instruction', instruction.trim());
    await apiUpload(`/api/sessions/${res.session.id}/upload`, fd);
    setView('chat');
    setSidebarOpen(false);
    await loadSessionDetail(res.session.id);
  };

  const handleNewChatWithPrompt = async (prompt: string) => {
    const res = await apiFetch<{ session: ChatSession }>('/api/sessions', {
      method: 'POST',
      body: JSON.stringify({ title: 'Sesi Belajar Baru' }),
    });
    setActiveSession(res.session);
    setView('chat');
    await apiFetch(`/api/sessions/${res.session.id}/chat`, {
      method: 'POST',
      body: JSON.stringify({ message: prompt }),
    });
    await loadSessionDetail(res.session.id);
  };

  const handleStartTopic = async (topic: TopicInfo) => {
    const res = await apiFetch<{ session: ChatSession }>('/api/sessions', {
      method: 'POST',
      body: JSON.stringify({ title: `Kuis ${topic.topic_label}`, topic: topic.title }),
    });
    await apiFetch('/api/quiz-run/start', {
      method: 'POST',
      body: JSON.stringify({ session_id: res.session.id, topic: topic.title }),
    });
    setView('chat');
    setSidebarOpen(false);
    await loadSessionDetail(res.session.id);
  };

  const handlePracticeTopicTitle = async (topicTitle: string) => {
    const found = topics.find((t) => t.title === topicTitle);
    const res = await apiFetch<{ session: ChatSession }>('/api/sessions', {
      method: 'POST',
      body: JSON.stringify({
        title: `Kuis ${found?.topic_label || topicTitle.replace(/_/g, ' ')}`,
        topic: topicTitle,
      }),
    });
    await apiFetch('/api/quiz-run/start', {
      method: 'POST',
      body: JSON.stringify({ session_id: res.session.id, topic: topicTitle }),
    });
    setView('chat');
    await loadSessionDetail(res.session.id);
  };

  const handleDeleteSession = async (sid: number, e: React.MouseEvent) => {
    e.stopPropagation();
    await apiFetch(`/api/sessions/${sid}`, { method: 'DELETE' });
    const rest = await loadSessions();
    if (activeSession?.id === sid) {
      if (rest.length > 0) await loadSessionDetail(rest[0].id);
      else {
        setActiveSession(null);
        setMessages([]);
      }
    }
  };

  const handleLogout = () => {
    setToken(null);
    setUser(null);
    setSessions([]);
    setActiveSession(null);
    setMessages([]);
    setProgress(null);
  };

  if (!authChecked) {
    return (
      <div className="clay-bg" style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
        <div className="animate-float">
          <NoetAvatar variant="noet" size={64} />
        </div>
      </div>
    );
  }

  // Unauthenticated view -> Lumpy-inspired warm clay Landing Page
  if (!user) {
    return (
      <>
        <LandingPage
          onOpenAuth={(mode, prompt) => {
            if (prompt) setQueuedPrompt(prompt);
            setAuthModal(mode);
          }}
          modelReady={health.modelReady}
          bankStats={{ questions: health.questions, topics: health.topics }}
        />
        {authModal && (
          <AuthModal
            initialMode={authModal}
            onClose={() => setAuthModal(null)}
            onAuthenticated={(u) => {
              setUser(u);
              setAuthModal(null);
            }}
          />
        )}
      </>
    );
  }

  // Authenticated Chatbot & Progress Dashboard Shell
  const activeDiff = activeSession?.current_difficulty || 'mudah';

  return (
    <div className="app-shell">
      {/* Sidebar: Brand + New Chat + Chat History + User Footer */}
      <aside className={`sidebar ${sidebarOpen ? 'mobile-open' : ''}`}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 16, padding: '0 4px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 9 }}>
            <NoetAvatar variant="noet" size={34} />
            <span className="font-display" style={{ fontSize: 23, fontWeight: 700 }}>Noet</span>
          </div>
          {sidebarOpen && (
            <button
              onClick={() => setSidebarOpen(false)}
              style={{ background: 'none', border: 'none', cursor: 'pointer' }}
              aria-label="Tutup menu"
            >
              <X size={20} />
            </button>
          )}
        </div>

        <button
          className="clay-btn clay-btn-ink"
          style={{ width: '100%', padding: '11px 14px', fontSize: 13.5, marginBottom: 12 }}
          onClick={handleNewChat}
        >
          <Plus size={17} /> Chat Belajar Baru
        </button>

        {/* Primary View Tabs */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 5, marginBottom: 16 }}>
          <button
            className="clay-btn"
            style={{
              width: '100%',
              justifyContent: 'flex-start',
              padding: '9px 12px',
              fontSize: 13.5,
              background: view === 'chat' ? '#fff' : 'transparent',
              color: view === 'chat' ? 'var(--violet)' : 'var(--ink)',
              boxShadow: view === 'chat' ? '0 4px 12px -6px rgba(114,83,255,0.28)' : 'none',
            }}
            onClick={() => { setView('chat'); setSidebarOpen(false); }}
          >
            <MessageSquare size={16} /> Chatbot Adaptif
          </button>
          <button
            className="clay-btn"
            style={{
              width: '100%',
              justifyContent: 'flex-start',
              padding: '9px 12px',
              fontSize: 13.5,
              background: view === 'progress' ? '#fff' : 'transparent',
              color: view === 'progress' ? 'var(--violet)' : 'var(--ink)',
              boxShadow: view === 'progress' ? '0 4px 12px -6px rgba(114,83,255,0.28)' : 'none',
            }}
            onClick={() => {
              setView('progress');
              setSidebarOpen(false);
              loadProgress().catch(() => {});
            }}
          >
            <BarChart3 size={16} /> Perkembangan & Matrix
          </button>
        </div>

        <div style={{ fontSize: 11, fontWeight: 800, textTransform: 'uppercase', letterSpacing: '0.06em', color: 'var(--ink-muted)', padding: '0 8px 6px' }}>
          Histori Chat ({sessions.length})
        </div>

        <div className="sidebar-scroll">
          {sessions.length === 0 ? (
            <div style={{ padding: '12px 8px', fontSize: 12.5, color: 'var(--ink-muted)' }}>
              Belum ada histori percakapan. Yuk mulai belajar!
            </div>
          ) : (
            sessions.map((s) => (
              <div
                key={s.id}
                className={`session-item ${activeSession?.id === s.id && view === 'chat' ? 'active' : ''}`}
                onClick={() => {
                  setView('chat');
                  setSidebarOpen(false);
                  loadSessionDetail(s.id);
                }}
              >
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div
                    style={{
                      fontSize: 13,
                      fontWeight: 700,
                      whiteSpace: 'nowrap',
                      overflow: 'hidden',
                      textOverflow: 'ellipsis',
                      color: 'var(--ink)',
                    }}
                  >
                    {s.title}
                  </div>
                  <div style={{ fontSize: 11, color: 'var(--ink-muted)', marginTop: 2 }}>
                    {s.attempt_count ? `${s.correct_count || 0}/${s.attempt_count} benar · ` : ''}
                    Level {s.current_difficulty}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={(e) => handleDeleteSession(s.id, e)}
                  title="Hapus histori"
                  style={{
                    background: 'none',
                    border: 'none',
                    padding: 4,
                    cursor: 'pointer',
                    color: '#a399ad',
                    borderRadius: 8,
                  }}
                >
                  <Trash2 size={14} />
                </button>
              </div>
            ))
          )}
        </div>

        {/* Logged-in User Card */}
        <div
          style={{
            marginTop: 10,
            paddingTop: 12,
            borderTop: '1.5px solid var(--border)',
            display: 'flex',
            alignItems: 'center',
            gap: 10,
          }}
        >
          <div
            style={{
              width: 36,
              height: 36,
              borderRadius: 999,
              background: user.avatar_color || '#7253FF',
              color: '#fff',
              fontWeight: 800,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              fontSize: 15,
              flexShrink: 0,
            }}
          >
            {user.name.charAt(0).toUpperCase()}
          </div>
          <div style={{ flex: 1, minWidth: 0 }}>
            <div style={{ fontSize: 13, fontWeight: 700, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
              {user.name}
            </div>
            <div style={{ fontSize: 11, color: 'var(--ink-muted)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
              {user.email}
            </div>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            title="Keluar"
            style={{
              background: '#fff',
              border: '1.5px solid var(--border)',
              borderRadius: 10,
              width: 32,
              height: 32,
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              color: '#574f63',
            }}
          >
            <LogOut size={15} />
          </button>
        </div>
      </aside>

      {/* Main Content Pane */}
      <main className="main-pane">
        <header className="topbar">
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, minWidth: 0 }}>
            <button
              type="button"
              className="mobile-menu-btn"
              onClick={() => setSidebarOpen(true)}
              style={{
                alignItems: 'center',
                justifyContent: 'center',
                background: '#fff',
                border: '1.5px solid var(--border)',
                borderRadius: 12,
                width: 36,
                height: 36,
                cursor: 'pointer',
              }}
              aria-label="Buka menu"
            >
              <Menu size={18} />
            </button>
            <div style={{ minWidth: 0 }}>
              <div className="font-display" style={{ fontSize: 18, fontWeight: 700, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                {view === 'progress' ? 'Personalization Matrix' : activeSession?.title || 'Belajar Bersama Noet'}
              </div>
              <div style={{ fontSize: 11.5, color: 'var(--ink-muted)' }}>
                {progress?.summary?.topics_studied
                  ? `${progress.summary.topics_studied} materi · Akurasi ${Math.round(progress.summary.overall_accuracy * 100)}%`
                  : 'Siap latihan hari ini'}
              </div>
            </div>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            {view === 'chat' && (
              <span className={`diff-pill diff-${activeDiff}`}>
                <NoetAvatar variant={activeDiff} size={18} />
                {activeDiff.charAt(0).toUpperCase() + activeDiff.slice(1)}
              </span>
            )}
          </div>
        </header>

        {view === 'chat' ? (
          <ChatWorkspace
            userName={user.name}
            session={activeSession}
            messages={messages}
            topics={topics}
            quizRuns={quizRuns}
            activeQuizRun={activeQuizRun}
            onRefreshSession={loadSessionDetail}
            onUpdateQuizRun={handleUpdateQuizRun}
            onNewChat={() => { handleNewChat().catch(() => {}); }}
            onNewChatWithPrompt={handleNewChatWithPrompt}
            onUploadFileCreateSession={handleUploadFileCreateSession}
            onStartTopic={handleStartTopic}
            onAfterAnswer={() => { loadProgress().catch(() => {}); }}
            pendingPrompt={queuedPrompt}
            onConsumePendingPrompt={() => setQueuedPrompt(null)}
          />
        ) : (
          <ProgressView
            progress={progress}
            topics={topics}
            loading={progressLoading}
            onRefresh={() => loadProgress().catch(() => {})}
            onPracticeTopic={handlePracticeTopicTitle}
          />
        )}
      </main>
    </div>
  );
}
