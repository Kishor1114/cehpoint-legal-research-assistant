
import { useCallback, useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import "./App.css";

const API_BASE = "http://127.0.0.1:8000/api";

async function apiRequest(path, options = {}) {
  const token = localStorage.getItem("cehpoint_access_token");

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...options.headers,
    },
  });

  const contentType = response.headers.get("content-type") || "";
  const data = contentType.includes("application/json")
    ? await response.json()
    : await response.text();

  if (!response.ok) {
    const message =
      typeof data === "object"
        ? data.detail || data.answer || "Request failed."
        : data;

    throw new Error(message || `HTTP ${response.status}`);
  }

  return data;
}

function formatDate(value) {
  if (!value) return "Recently";
  return new Date(value).toLocaleString();
}

function App() {
  // Authentication state
  const [token, setToken] = useState(
    () => localStorage.getItem("cehpoint_access_token")
  );
  const [currentUser, setCurrentUser] = useState(null);
  const [authMode, setAuthMode] = useState("login");
  const [authEmail, setAuthEmail] = useState("");
  const [authPassword, setAuthPassword] = useState("");
  const [authLoading, setAuthLoading] = useState(false);
  const [authChecking, setAuthChecking] = useState(true);
  const [authError, setAuthError] = useState("");

  const [page, setPage] = useState("research");
  const [evaluation, setEvaluation] = useState(null);
  const [evaluationLoading, setEvaluationLoading] = useState(false);
  const [evaluationError, setEvaluationError] = useState("");

  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [sources, setSources] = useState([]);
  const [researchStatus, setResearchStatus] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [expandedSource, setExpandedSource] = useState(null);

  const [threads, setThreads] = useState([]);
  const [activeThreadId, setActiveThreadId] = useState(null);
  const [activeThread, setActiveThread] = useState(null);
  const [threadLoading, setThreadLoading] = useState(false);

  const [documents, setDocuments] = useState([]);
  const [selectedDocument, setSelectedDocument] = useState(null);
  const [sections, setSections] = useState([]);
  const [librarySearch, setLibrarySearch] = useState("");
  const [libraryResults, setLibraryResults] = useState(null);
  const [libraryLoading, setLibraryLoading] = useState(false);

  const [pins, setPins] = useState([]);
  const [pinLoading, setPinLoading] = useState(false);
  const [notice, setNotice] = useState("");

  // Login and registration
  const handleAuth = async (event) => {
    event.preventDefault();

    setAuthLoading(true);
    setAuthError("");

    try {
      const endpoint =
        authMode === "login" ? "/auth/login" : "/auth/register";

      const data = await apiRequest(endpoint, {
        method: "POST",
        body: JSON.stringify({
          email: authEmail.trim(),
          password: authPassword,
        }),
      });

      localStorage.setItem("cehpoint_access_token", data.access_token);

      setToken(data.access_token);
      setCurrentUser({
        id: data.id,
        email: data.email,
      });

      setAuthPassword("");
    } catch (err) {
      setAuthError(err.message || "Authentication failed.");
    } finally {
      setAuthLoading(false);
    }
  };

  // Logout
  const logout = () => {
    localStorage.removeItem("cehpoint_access_token");

    setToken(null);
    setCurrentUser(null);

    setThreads([]);
    setActiveThread(null);
    setActiveThreadId(null);
    setPins([]);
    setDocuments([]);
    setSelectedDocument(null);
    setSections([]);
    setLibraryResults(null);

    setAnswer("");
    setSources([]);
    setQuestion("");
    setEvaluation(null);

    setPage("research");
    setAuthPassword("");
    setAuthError("");
    setError("");
    setNotice("");
  };

  // Verify stored login session
  useEffect(() => {
    const verifySession = async () => {
      if (!token) {
        setCurrentUser(null);
        setAuthChecking(false);
        return;
      }

      setAuthChecking(true);

      try {
        const user = await apiRequest("/auth/me");
        setCurrentUser(user);
      } catch {
        localStorage.removeItem("cehpoint_access_token");
        setToken(null);
        setCurrentUser(null);
      } finally {
        setAuthChecking(false);
      }
    };

    verifySession();
  }, [token]);

  const refreshThreads = useCallback(async () => {
    const data = await apiRequest("/threads");
    setThreads(data.threads || []);
  }, []);

  const refreshPins = useCallback(async (threadId) => {
    if (!threadId) {
      setPins([]);
      return;
    }

    const data = await apiRequest(`/threads/${threadId}`);
    setPins(data.pins || []);
    setActiveThread(data);
  }, []);

  const openThread = async (threadId, targetPage = "history") => {
    setThreadLoading(true);
    setError("");

    try {
      const data = await apiRequest(`/threads/${threadId}`);

      setActiveThreadId(threadId);
      setActiveThread(data);
      setPins(data.pins || []);
      setPage(targetPage);

      setAnswer("");
      setSources([]);
      setQuestion("");
      setNotice("");
    } catch (err) {
      setError(err.message);
    } finally {
      setThreadLoading(false);
    }
  };

  const createThread = async () => {
    const title = window.prompt("Enter a title for your research thread:");

    if (!title || !title.trim()) return;

    try {
      const data = await apiRequest("/threads", {
        method: "POST",
        body: JSON.stringify({ title: title.trim() }),
      });

      await refreshThreads();
      await openThread(data.id);

      setNotice("Research thread created successfully.");
    } catch (err) {
      setError(err.message);
    }
  };

  const startNewResearch = () => {
    setPage("research");
    setActiveThreadId(null);
    setActiveThread(null);
    setQuestion("");
    setAnswer("");
    setSources([]);
    setError("");
    setNotice("");
    setExpandedSource(null);
  };

  const askQuestion = async (event) => {
    event.preventDefault();

    if (question.trim().length < 3) {
      setError(
        "Please enter a legal research question of at least 3 characters."
      );
      return;
    }

    setLoading(true);
    setError("");
    setAnswer("");
    setSources([]);
    setExpandedSource(null);
    setResearchStatus("");

    try {
      const payload = {
        question: question.trim(),
        limit: 5,
      };

      if (activeThreadId) {
        payload.thread_id = activeThreadId;
      }

      const data = await apiRequest("/research/ask", {
        method: "POST",
        body: JSON.stringify(payload),
      });

      setAnswer(data.answer || "No answer was generated.");
      setSources(data.sources || []);
      setResearchStatus(data.status || "success");

      if (activeThreadId) {
        await refreshPins(activeThreadId);
        await refreshThreads();
      }
    } catch (err) {
      setError(err.message || "Unable to complete legal research.");
    } finally {
      setLoading(false);
    }
  };

  const loadEvaluation = async () => {
    setEvaluationLoading(true);
    setEvaluationError("");

    try {
      const data = await apiRequest("/evaluation/summary");
      setEvaluation(data);
    } catch (err) {
      setEvaluationError(
        err.message || "Unable to load evaluation results."
      );
    } finally {
      setEvaluationLoading(false);
    }
  };

  const loadDocuments = useCallback(async () => {
    setLibraryLoading(true);
    setError("");

    try {
      const data = await apiRequest("/library/documents");
      setDocuments(data.documents || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLibraryLoading(false);
    }
  }, []);

  const openDocument = async (document) => {
    setSelectedDocument(document);
    setLibraryLoading(true);
    setLibraryResults(null);
    setSections([]);
    setError("");

    try {
      const data = await apiRequest(
        `/library/documents/${document.id}/sections?include_text=true`
      );

      setSections(data.sections || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLibraryLoading(false);
    }
  };

  const searchLibrary = async (event) => {
    event.preventDefault();

    if (librarySearch.trim().length < 2) {
      setError(
        "Enter at least 2 characters to search the legal library."
      );
      return;
    }

    setLibraryLoading(true);
    setError("");
    setSelectedDocument(null);
    setSections([]);

    try {
      const data = await apiRequest(
        `/library/search?q=${encodeURIComponent(
          librarySearch.trim()
        )}&limit=30`
      );

      setLibraryResults(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLibraryLoading(false);
    }
  };

  const clearLibrarySearch = () => {
    setLibrarySearch("");
    setLibraryResults(null);
    setSelectedDocument(null);
    setSections([]);
    setError("");
  };

  const savePin = async (source) => {
    if (!activeThreadId) {
      setNotice(
        "Create or open a research thread before saving a source."
      );
      return;
    }

    const sourceTitle =
      source.title ||
      `${source.node_type === "rule" ? "Rule" : "Section"} ${
        source.section_number
      }`;

    try {
      await apiRequest(`/threads/${activeThreadId}/pins`, {
        method: "POST",
        body: JSON.stringify({
          pin_type: "source",
          title: sourceTitle,
          content: source.text || sourceTitle,
          citation_data: source,
        }),
      });

      await refreshPins(activeThreadId);
      await refreshThreads();

      setNotice("Source saved to Pinned Notes.");
    } catch (err) {
      setError(err.message);
    }
  };

  const deletePin = async (pinId, threadId = activeThreadId) => {
    if (!threadId) return;

    try {
      await apiRequest(`/threads/${threadId}/pins/${pinId}`, {
        method: "DELETE",
      });

      await refreshPins(threadId);
      await refreshThreads();

      setNotice("Pinned item removed.");
    } catch (err) {
      setError(err.message);
    }
  };

  // Export protected research note with authentication
  const openPrintableNote = async (threadId) => {
    if (!threadId) {
      setError(
        "Open a research thread before exporting its research note."
      );
      return;
    }

    const printWindow = window.open("", "_blank");

    if (!printWindow) {
      setError("Please allow pop-ups to export your research note.");
      return;
    }

    try {
      const storedToken = localStorage.getItem(
        "cehpoint_access_token"
      );

      const response = await fetch(
        `${API_BASE}/threads/${threadId}/note`,
        {
          headers: storedToken
            ? { Authorization: `Bearer ${storedToken}` }
            : {},
        }
      );

      if (!response.ok) {
        const message = await response.text();
        throw new Error(
          message || "Unable to export research note."
        );
      }

      const html = await response.text();
      const blob = new Blob([html], { type: "text/html" });
      const objectUrl = URL.createObjectURL(blob);

      printWindow.location.href = objectUrl;
    } catch (err) {
      printWindow.close();
      setError(err.message || "Unable to export research note.");
    }
  };

  // Load workspace data only after authentication
  useEffect(() => {
    if (!currentUser) return;

    refreshThreads().catch((err) => setError(err.message));
    loadDocuments();
  }, [currentUser, refreshThreads, loadDocuments]);

  useEffect(() => {
    if (currentUser && page === "pins" && activeThreadId) {
      refreshPins(activeThreadId).catch((err) =>
        setError(err.message)
      );
    }
  }, [currentUser, page, activeThreadId, refreshPins]);

  useEffect(() => {
    if (currentUser && page === "evaluation") {
      loadEvaluation();
    }
  }, [currentUser, page]);

  const renderSectionTree = (nodes, depth = 0) =>
    nodes.map((node) => {
      const displayTitle =
        node.title ||
        (node.full_text
          ? node.full_text.slice(0, 110).trim() +
            (node.full_text.length > 110 ? "..." : "")
          : "Provision text unavailable");

      return (
        <details
          className="library-tree-node"
          key={node.id}
        >
          <summary
            style={{ paddingLeft: `${depth * 18 + 12}px` }}
          >
            <span className="tree-number">
              {node.node_type === "chapter"
                ? "Chapter"
                : node.node_type === "rule"
                  ? "Rule"
                  : node.node_type === "schedule"
                    ? "Schedule"
                    : node.section_number || node.node_type}
            </span>

            <span className="tree-title">
              {displayTitle}
            </span>

            <span className="tree-pages">
              {node.page_start ? `p. ${node.page_start}` : ""}
            </span>
          </summary>

          {node.full_text && (
            <div className="library-section-text">
              {node.full_text}
            </div>
          )}

          {node.children?.length > 0 && (
            <div className="library-tree-children">
              {renderSectionTree(node.children, depth + 1)}
            </div>
          )}
        </details>
      );
    });

  const renderSidebarLink = (target, icon, label) => (
    <button
      className={`sidebar-link ${
        page === target ? "active" : ""
      }`}
      onClick={() => {
        setPage(target);
        setError("");
        setNotice("");
      }}
      key={target}
    >
      <span>{icon}</span>
      {label}
    </button>
  );

  // Authentication loading screen
  if (authChecking) {
    return (
      <div className="app-container">
        <div className="empty-panel">
          <h2>Loading your workspace...</h2>
        </div>
      </div>
    );
  }

  // Login and registration screen
  if (!currentUser) {
    return (
      <div className="app-container">
        <main
          style={{
            minHeight: "100vh",
            width: "100%",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            padding: "24px",
          }}
        >
          <form
            onSubmit={handleAuth}
            style={{
              width: "100%",
              maxWidth: "420px",
              padding: "32px",
              borderRadius: "16px",
              background: "var(--card-bg, #ffffff)",
              boxShadow: "0 8px 35px rgba(0,0,0,0.08)",
            }}
          >
            <div
              className="brand"
              style={{ marginBottom: "28px" }}
            >
              <div className="brand-icon">C</div>
              <div>
                <h2>Cehpoint</h2>
                <span>LEGAL RESEARCH</span>
              </div>
            </div>

            <h1>
              {authMode === "login"
                ? "Welcome back"
                : "Create your account"}
            </h1>

            <p>
              {authMode === "login"
                ? "Sign in to access your legal research workspace."
                : "Register to start your legal research workspace."}
            </p>

            {authError && (
              <div className="error-message">
                {authError}
              </div>
            )}

            <label htmlFor="auth-email">
              Email address
            </label>

            <input
              id="auth-email"
              type="email"
              value={authEmail}
              onChange={(event) =>
                setAuthEmail(event.target.value)
              }
              placeholder="you@example.com"
              required
              autoComplete="email"
              style={{
                width: "100%",
                padding: "12px",
                margin: "8px 0 18px",
              }}
            />

            <label htmlFor="auth-password">
              Password
            </label>

            <input
              id="auth-password"
              type="password"
              value={authPassword}
              onChange={(event) =>
                setAuthPassword(event.target.value)
              }
              placeholder="At least 8 characters"
              required
              minLength={authMode === "register" ? 8 : 1}
              maxLength={128}
              autoComplete={
                authMode === "login"
                  ? "current-password"
                  : "new-password"
              }
              style={{
                width: "100%",
                padding: "12px",
                margin: "8px 0 20px",
              }}
            />

            <button
              type="submit"
              disabled={authLoading}
              style={{ width: "100%" }}
            >
              {authLoading
                ? "Please wait..."
                : authMode === "login"
                  ? "Sign In"
                  : "Create Account"}
            </button>

            <p
              style={{
                textAlign: "center",
                marginTop: "20px",
              }}
            >
              {authMode === "login"
                ? "Don't have an account?"
                : "Already have an account?"}

              <button
                type="button"
                className="text-button"
                onClick={() => {
                  setAuthMode(
                    authMode === "login"
                      ? "register"
                      : "login"
                  );
                  setAuthError("");
                }}
              >
                {authMode === "login"
                  ? " Register"
                  : " Sign In"}
              </button>
            </p>
          </form>
        </main>
      </div>
    );
  }

  return (
    <div className="app-container">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">C</div>
          <div>
            <h2>Cehpoint</h2>
            <span>LEGAL RESEARCH</span>
          </div>
        </div>

        <button
          className="new-research"
          onClick={startNewResearch}
        >
          <span>＋</span> New Research
        </button>

        <div className="sidebar-section">
          <p className="sidebar-label">WORKSPACE</p>

          {renderSidebarLink("research", "◷", "Legal Research")}
          {renderSidebarLink("library", "◈", "Legal Library")}
          {renderSidebarLink("history", "▤", "Research History")}
          {renderSidebarLink("pins", "▣", "Pinned Notes")}
          {renderSidebarLink("evaluation", "▥", "Evaluation")}
        </div>

        <div className="sidebar-bottom">
          <div className="status-indicator">
            <span className="status-dot"></span>
            Research workspace
          </div>
          <p>Version 0.1.0</p>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <div>
            <span className="breadcrumb">Workspace</span>
            <span className="breadcrumb-divider">/</span>
            <strong>
              {{
                research: "Legal Research",
                library: "Legal Library",
                history: "Research History",
                pins: "Pinned Notes",
                evaluation: "Evaluation",
              }[page]}
            </strong>
          </div>

          <div className="topbar-right">
            <span className="jurisdiction">India</span>
            <span>{currentUser.email}</span>
            <button
              className="text-button"
              onClick={logout}
              title="Sign out"
            >
              Logout
            </button>
          </div>
        </header>

        <section className="research-content">
          {error && (
            <div className="error-message">
              <strong>Something went wrong</strong>
              <p>{error}</p>
              <button
                className="text-button"
                onClick={() => setError("")}
              >
                Dismiss
              </button>
            </div>
          )}

          {notice && (
            <div className="success-message">
              {notice}
              <button onClick={() => setNotice("")}>
                ×
              </button>
            </div>
          )}

          {page === "research" && (
            <>
              <div className="page-heading">
                <div className="eyebrow">
                  INDIAN LEGAL RESEARCH
                </div>
                <h1>Legal Research Assistant</h1>
                <p>
                  Research Indian IT and data protection legislation
                  with source-grounded answers and citations.
                </p>
              </div>

              <div className="active-thread-bar">
                <span>
                  {activeThreadId
                    ? `Continuing thread: ${
                        activeThread?.title || `#${activeThreadId}`
                      }`
                    : "New research session — not linked to a saved thread"}
                </span>

                {activeThreadId && (
                  <button
                    onClick={() =>
                      openPrintableNote(activeThreadId)
                    }
                  >
                    Print / Export
                  </button>
                )}

                {!activeThreadId && (
                  <button onClick={createThread}>
                    Create research thread
                  </button>
                )}
              </div>

              <form
                className="question-form"
                onSubmit={askQuestion}
              >
                <label htmlFor="question">
                  What would you like to research?
                </label>

                <textarea
                  id="question"
                  placeholder="Example: What are the obligations of a Data Fiduciary under the DPDP Act?"
                  value={question}
                  onChange={(event) =>
                    setQuestion(event.target.value)
                  }
                  rows={4}
                  disabled={loading}
                />

                <div className="form-footer">
                  <span>
                    Answers are grounded in your legal document library.
                  </span>

                  <button type="submit" disabled={loading}>
                    {loading
                      ? "Researching..."
                      : "Research Question →"}
                  </button>
                </div>
              </form>

              {loading && (
                <div className="loading-card">
                  <div className="loader"></div>
                  <div>
                    <strong>
                      Researching legal sources...
                    </strong>
                    <p>
                      Retrieving relevant provisions and generating an answer.
                    </p>
                  </div>
                </div>
              )}

              {answer && (
                <section className="results-section">
                  <div className="results-heading">
                    <div>
                      <div className="eyebrow">
                        RESEARCH RESULT
                      </div>
                      <h2>Research Answer</h2>
                    </div>

                    <span className="result-status">
                      {researchStatus === "success"
                        ? "Completed"
                        : researchStatus}
                    </span>
                  </div>

                  <div className="answer-card">
                    <div className="answer-label">
                      <span className="answer-icon">✦</span>
                      AI-GENERATED LEGAL RESEARCH
                    </div>

                    <div className="answer-text">
                      <ReactMarkdown
                        remarkPlugins={[remarkGfm]}
                      >
                        {answer}
                      </ReactMarkdown>
                    </div>
                  </div>

                  <div className="sources-heading">
                    <div>
                      <h2>Source References</h2>
                      <p>
                        {sources.length} source
                        {sources.length === 1 ? "" : "s"} retrieved.
                      </p>
                    </div>
                  </div>

                  <div className="source-list">
                    {sources.map((source, index) => (
                      <div
                        className="source-card"
                        key={source.source_id || index}
                      >
                        <div className="source-main">
                          <div className="source-icon">◈</div>

                          <div className="source-details">
                            <h3>{source.document}</h3>
                            <p>
                              {source.node_type === "schedule"
                                ? source.title
                                : `${
                                    source.node_type === "rule"
                                      ? "Rule"
                                      : "Section"
                                  } ${source.section_number}`}
                            </p>
                            <span>
                              Pages {source.pages?.start ?? "—"}–
                              {source.pages?.end ?? "—"}
                            </span>
                          </div>

                          <button
                            className="view-source"
                            onClick={() =>
                              setExpandedSource(
                                expandedSource ===
                                  (source.source_id || index)
                                  ? null
                                  : source.source_id || index
                              )
                            }
                          >
                            {expandedSource ===
                            (source.source_id || index)
                              ? "Hide"
                              : "View source"}
                          </button>

                          <button
                            className="view-source"
                            onClick={() => savePin(source)}
                          >
                            + Pin
                          </button>
                        </div>

                        {expandedSource ===
                          (source.source_id || index) && (
                          <div className="source-text">
                            <strong>Original source text</strong>
                            <p>{source.text}</p>
                            <span>{source.source_filename}</span>
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                </section>
              )}

              {!answer && !loading && !error && (
                <div className="empty-state">
                  <div className="empty-icon">§</div>
                  <h3>Start your legal research</h3>
                  <p>
                    Ask a question about the Information Technology Act,
                    DPDP Act or related rules. Your research answer and
                    supporting sources will appear here.
                  </p>
                </div>
              )}

              <footer className="disclaimer">
                <strong>Research disclaimer:</strong> AI-generated research is
                provided for informational purposes. Verify original
                legislation, amendments and commencement notifications
                before relying on any legal interpretation.
              </footer>
            </>
          )}

          {page === "evaluation" && (
            <>
              <div className="page-heading">
                <div className="eyebrow">SYSTEM QUALITY</div>
                <h1>Evaluation Dashboard</h1>
                <p>
                  Retrieval benchmark results and answer-quality evaluation
                  status for the legal research assistant.
                </p>
              </div>

              {evaluationLoading && (
                <div className="loading-card">
                  <div className="loader"></div>
                  <div>
                    <strong>
                      Loading evaluation results...
                    </strong>
                    <p>
                      Fetching the latest benchmark summary.
                    </p>
                  </div>
                </div>
              )}

              {evaluationError && (
                <div className="empty-panel">
                  <h3>Could not load evaluation results</h3>
                  <p>{evaluationError}</p>
                  <button onClick={loadEvaluation}>
                    Try again
                  </button>
                </div>
              )}

              {!evaluationLoading &&
                !evaluationError &&
                evaluation && (
                  <>
                    <div className="evaluation-metrics-grid">
                      <article className="evaluation-metric-card">
                        <span>Total benchmark questions</span>
                        <strong>
                          {evaluation.total_questions ?? "—"}
                        </strong>
                        <small>
                          Curated retrieval benchmark
                        </small>
                      </article>

                      <article className="evaluation-metric-card">
                        <span>Hit@{evaluation.top_k ?? 5}</span>
                        <strong>
                          {evaluation.overall_metrics?.hit_at_5 == null
                            ? "—"
                            : `${(
                                evaluation.overall_metrics.hit_at_5 *
                                100
                              ).toFixed(1)}%`}
                        </strong>
                        <small>
                          {evaluation.overall_metrics?.hits ?? 0} successful
                          retrievals
                        </small>
                      </article>

                      <article className="evaluation-metric-card">
                        <span>Mean Reciprocal Rank</span>
                        <strong>
                          {evaluation.overall_metrics?.mrr == null
                            ? "—"
                            : Number(
                                evaluation.overall_metrics.mrr
                              ).toFixed(4)}
                        </strong>
                        <small>
                          Ranking quality across benchmark questions
                        </small>
                      </article>

                      <article className="evaluation-metric-card">
                        <span>Expected source recall</span>
                        <strong>
                          {evaluation.overall_metrics
                            ?.expected_source_recall == null
                            ? "—"
                            : `${(
                                evaluation.overall_metrics
                                  .expected_source_recall * 100
                              ).toFixed(1)}%`}
                        </strong>
                        <small>
                          {evaluation.overall_metrics?.misses ?? 0} retrieval
                          misses
                        </small>
                      </article>
                    </div>

                    <section className="evaluation-panel">
                      <div className="evaluation-panel-heading">
                        <div>
                          <h2>Category performance</h2>
                          <p>
                            Retrieval metrics grouped by legal document
                            category.
                          </p>
                        </div>
                      </div>

                      <div className="evaluation-table-wrap">
                        <table className="evaluation-table">
                          <thead>
                            <tr>
                              <th>Category</th>
                              <th>Questions</th>
                              <th>Hits</th>
                              <th>Hit@5</th>
                              <th>MRR</th>
                            </tr>
                          </thead>

                          <tbody>
                            {Object.entries(
                              evaluation.category_metrics || {}
                            ).map(([category, metrics]) => (
                              <tr key={category}>
                                <td>{category}</td>
                                <td>{metrics.total ?? "—"}</td>
                                <td>{metrics.hits ?? "—"}</td>
                                <td>
                                  {metrics.hit_at_5 == null
                                    ? "—"
                                    : `${(
                                        metrics.hit_at_5 * 100
                                      ).toFixed(1)}%`}
                                </td>
                                <td>
                                  {metrics.mrr == null
                                    ? "—"
                                    : Number(metrics.mrr).toFixed(4)}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </section>

                    <section className="evaluation-panel">
                      <div className="evaluation-panel-heading">
                        <div>
                          <h2>Answer quality</h2>
                          <p>
                            These metrics require answer-level evaluation
                            and are kept separate from retrieval benchmark
                            scores.
                          </p>
                        </div>
                      </div>

                      <div className="evaluation-quality-grid">
                        <article className="evaluation-quality-card">
                          <span>Citation accuracy</span>
                          <strong>
                            {evaluation.answer_quality_metrics
                              ?.citation_accuracy == null
                              ? "Not evaluated"
                              : `${(
                                  evaluation.answer_quality_metrics
                                    .citation_accuracy * 100
                                ).toFixed(1)}%`}
                          </strong>
                        </article>

                        <article className="evaluation-quality-card">
                          <span>Refusal rate</span>
                          <strong>
                            {evaluation.answer_quality_metrics
                              ?.refusal_rate == null
                              ? "Not evaluated"
                              : `${(
                                  evaluation.answer_quality_metrics
                                    .refusal_rate * 100
                                ).toFixed(1)}%`}
                          </strong>
                        </article>
                      </div>

                      {evaluation.answer_quality_metrics?.message && (
                        <p className="evaluation-note">
                          {evaluation.answer_quality_metrics.message}
                        </p>
                      )}
                    </section>

                    <button
                      className="secondary-button"
                      onClick={loadEvaluation}
                      disabled={evaluationLoading}
                    >
                      Refresh evaluation
                    </button>
                  </>
                )}
            </>
          )}

          {page === "history" && (
            <>
              <div className="page-heading">
                <div className="eyebrow">YOUR WORKSPACE</div>
                <h1>Research History</h1>
                <p>
                  Reopen previous research conversations and continue your work.
                </p>
              </div>

              <div className="section-toolbar">
                <span>
                  {threads.length} saved research thread(s)
                </span>
                <button onClick={createThread}>
                  ＋ New Thread
                </button>
              </div>

              {threadLoading && (
                <p>Loading research thread...</p>
              )}

              <div className="history-layout">
                <div className="history-list">
                  {threads.length === 0 && (
                    <div className="empty-panel">
                      <h3>No research threads yet</h3>
                      <p>
                        Create a thread to save your legal research
                        conversations.
                      </p>
                    </div>
                  )}

                  {threads.map((thread) => (
                    <button
                      className={`history-card ${
                        activeThreadId === thread.id
                          ? "selected"
                          : ""
                      }`}
                      key={thread.id}
                      onClick={() => openThread(thread.id)}
                    >
                      <strong>{thread.title}</strong>
                      <span>
                        Updated {formatDate(thread.updated_at)}
                      </span>
                      <small>
                        {thread.message_count} messages ·{" "}
                        {thread.pin_count} pins
                      </small>
                    </button>
                  ))}
                </div>

                <div className="thread-detail">
                  {activeThread ? (
                    <>
                      <div className="thread-detail-header">
                        <div>
                          <h2>{activeThread.title}</h2>
                          <span>
                            Thread #{activeThread.id}
                          </span>
                        </div>

                        <div className="thread-actions">
                          <button
                            onClick={() =>
                              openPrintableNote(activeThread.id)
                            }
                          >
                            Print / Export
                          </button>

                          <button
                            onClick={() => {
                              setPage("research");
                              setQuestion("");
                              setAnswer("");
                              setSources([]);
                            }}
                          >
                            Continue Research
                          </button>
                        </div>
                      </div>

                      <div className="conversation-list">
                        {(activeThread.messages || []).map(
                          (message) => (
                            <article
                              className={`conversation-message ${message.role}`}
                              key={message.id}
                            >
                              <div className="conversation-role">
                                {message.role === "user"
                                  ? "Your question"
                                  : "Research answer"}
                                <span>
                                  {formatDate(message.created_at)}
                                </span>
                              </div>

                              <div className="answer-text">
                                <ReactMarkdown
                                  remarkPlugins={[remarkGfm]}
                                >
                                  {message.content}
                                </ReactMarkdown>
                              </div>
                            </article>
                          )
                        )}

                        {activeThread.messages?.length === 0 && (
                          <p>
                            This thread has no messages yet.
                          </p>
                        )}
                      </div>
                    </>
                  ) : (
                    <div className="empty-panel">
                      <h3>Select a research thread</h3>
                      <p>
                        Choose a saved thread to see its conversation.
                      </p>
                    </div>
                  )}
                </div>
              </div>
            </>
          )}

          {page === "library" && (
            <>
              <div className="page-heading">
                <div className="eyebrow">
                  LEGISLATION AND REGULATIONS
                </div>
                <h1>Legal Library</h1>
                <p>
                  Browse your indexed Indian IT and data protection
                  documents and provisions.
                </p>
              </div>

              <form
                className="library-search"
                onSubmit={searchLibrary}
              >
                <input
                  value={librarySearch}
                  onChange={(event) =>
                    setLibrarySearch(event.target.value)
                  }
                  placeholder="Search legislation, sections, rules or legal text..."
                />

                <button
                  type="submit"
                  disabled={libraryLoading}
                >
                  Search
                </button>

                <button
                  type="button"
                  className="secondary-button"
                  onClick={clearLibrarySearch}
                >
                  Clear
                </button>
              </form>

              {libraryLoading && (
                <p>Loading legal library...</p>
              )}

              {libraryResults && (
                <div className="library-results">
                  <h2>
                    Search results for “{libraryResults.query}”
                  </h2>

                  <p>
                    {libraryResults.total_documents} document matches ·{" "}
                    {libraryResults.total_sections} provision matches
                  </p>

                  {libraryResults.documents.map((doc) => (
                    <button
                      className="library-result-card"
                      key={`doc-${doc.id}`}
                      onClick={() =>
                        openDocument(
                          documents.find(
                            (item) => item.id === doc.id
                          ) || doc
                        )
                      }
                    >
                      <strong>{doc.title}</strong>
                      <span>
                        Document · {doc.document_type}
                      </span>
                    </button>
                  ))}

                  {libraryResults.sections.map((section) => (
                    <button
                      className="library-result-card"
                      key={`section-${section.id}`}
                      onClick={() => {
                        const doc = documents.find(
                          (item) =>
                            item.id === section.document_id
                        );

                        if (doc) {
                          openDocument(doc);
                        } else {
                          setError(
                            "Document details could not be found."
                          );
                        }
                      }}
                    >
                      <strong>
                        {section.document_title} —{" "}
                        {section.node_type} {section.section_number}
                      </strong>

                      <span>{section.title}</span>
                      <p>{section.snippet}</p>
                    </button>
                  ))}
                </div>
              )}

              {!libraryResults && (
                <div className="library-layout">
                  <div className="document-list">
                    <h2>
                      Legal Documents ({documents.length})
                    </h2>

                    {documents.map((document) => (
                      <button
                        className={`document-card ${
                          selectedDocument?.id === document.id
                            ? "selected"
                            : ""
                        }`}
                        key={document.id}
                        onClick={() => openDocument(document)}
                      >
                        <strong>
                          {document.short_title || document.title}
                        </strong>

                        <span>{document.document_type}</span>

                        <small>
                          {document.section_count} indexed sections
                        </small>
                      </button>
                    ))}
                  </div>

                  <div className="section-browser">
                    {selectedDocument ? (
                      <>
                        <div className="section-browser-heading">
                          <div>
                            <h2>{selectedDocument.title}</h2>
                            <p>
                              {selectedDocument.issuing_authority ||
                                "Indian legislation"}
                            </p>
                          </div>

                          <button
                            className="secondary-button"
                            onClick={() => {
                              setSelectedDocument(null);
                              setSections([]);
                            }}
                          >
                            Back
                          </button>
                        </div>

                        {sections.length ? (
                          <div className="library-tree">
                            {renderSectionTree(sections)}
                          </div>
                        ) : (
                          <p>
                            No sections available for this document.
                          </p>
                        )}
                      </>
                    ) : (
                      <div className="empty-panel">
                        <h3>Select a legal document</h3>
                        <p>
                          Its hierarchical section tree will appear here.
                        </p>
                      </div>
                    )}
                  </div>
                </div>
              )}
            </>
          )}

          {page === "pins" && (
            <>
              <div className="page-heading">
                <div className="eyebrow">
                  SAVED REFERENCES
                </div>
                <h1>Pinned Notes</h1>
                <p>
                  Review and manage findings and source references
                  saved to research threads.
                </p>
              </div>

              <div className="section-toolbar">
                <span>
                  {activeThread
                    ? `Showing pins from: ${activeThread.title}`
                    : "Select a research thread to view its pins."}
                </span>

                <select
                  value={activeThreadId || ""}
                  onChange={(event) => {
                    const id = Number(event.target.value);

                    if (id) {
                      openThread(id, "pins");
                    }
                  }}
                  aria-label="Select research thread"
                >
                  <option value="">Select a thread</option>

                  {threads.map((thread) => (
                    <option
                      value={thread.id}
                      key={thread.id}
                    >
                      {thread.title}
                    </option>
                  ))}
                </select>
              </div>

              {pinLoading && (
                <p>Loading pinned notes...</p>
              )}

              {activeThreadId && (
                <div className="pin-list">
                  {pins.length === 0 && (
                    <div className="empty-panel">
                      <h3>No pinned items</h3>
                      <p>
                        Pin a source from a research answer to save it here.
                      </p>
                    </div>
                  )}

                  {pins.map((pin) => (
                    <article
                      className="pin-card"
                      key={pin.id}
                    >
                      <div className="pin-card-header">
                        <span className="pin-type">
                          {pin.pin_type}
                        </span>
                        <span>
                          {formatDate(pin.created_at)}
                        </span>
                      </div>

                      <h3>{pin.title}</h3>
                      <p>{pin.content}</p>

                      <div className="pin-card-footer">
                        <span>
                          {pin.source_document_id
                            ? `Document #${pin.source_document_id}`
                            : "Saved research reference"}
                        </span>

                        <button
                          className="danger-button"
                          onClick={() => deletePin(pin.id)}
                        >
                          Remove Pin
                        </button>
                      </div>
                    </article>
                  ))}

                  <button
                    className="export-button"
                    onClick={() =>
                      openPrintableNote(activeThreadId)
                    }
                  >
                    Print / Export Thread Note
                  </button>
                </div>
              )}
            </>
          )}
        </section>
      </main>
    </div>
  );
}

export default App;
