
import { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import "./App.css";

const API_URL = "http://127.0.0.1:8000/api/research/ask";

function App() {
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [sources, setSources] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [expandedSource, setExpandedSource] = useState(null);

  const askQuestion = async (e) => {
    e.preventDefault();

    if (!question.trim()) {
      setError("Please enter a legal research question.");
      return;
    }

    setLoading(true);
    setError("");
    setAnswer("");
    setSources([]);
    setExpandedSource(null);

    try {
      const response = await fetch(API_URL, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          question: question.trim(),
          limit: 5,
        }),
      });

      if (!response.ok) {
        throw new Error(`Request failed with status ${response.status}`);
      }

      const data = await response.json();

      if (data.status !== "success") {
        throw new Error(
          data.answer || "Unable to generate a legal research answer."
        );
      }

      setAnswer(data.answer || "No answer was generated.");
      setSources(data.sources || []);
    } catch (err) {
      setError(
        err.message ||
          "Unable to connect to the research server. Please try again."
      );
    } finally {
      setLoading(false);
    }
  };

  const resetResearch = () => {
    setQuestion("");
    setAnswer("");
    setSources([]);
    setError("");
    setExpandedSource(null);
  };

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

        <button className="new-research" onClick={resetResearch}>
          <span>＋</span> New Research
        </button>

        <div className="sidebar-section">
          <p className="sidebar-label">WORKSPACE</p>
          <div className="sidebar-link active">
            <span>⌕</span> Legal Research
          </div>
          <div className="sidebar-link">
            <span>▤</span> Legal Library
            <span className="coming-soon">Soon</span>
          </div>
          <div className="sidebar-link">
            <span>▧</span> Saved Research
            <span className="coming-soon">Soon</span>
          </div>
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
            <strong>Legal Research</strong>
          </div>

          <div className="topbar-right">
            <span className="jurisdiction">India</span>
            <div className="profile-icon">K</div>
          </div>
        </header>

        <section className="research-content">
          <div className="page-heading">
            <div className="eyebrow">INDIAN LEGAL RESEARCH</div>
            <h1>Legal Research Assistant</h1>
            <p>
              Research Indian IT and data protection legislation with
              source-grounded answers and citations.
            </p>
          </div>

          <form className="question-form" onSubmit={askQuestion}>
            <label htmlFor="question">
              What would you like to research?
            </label>

            <textarea
              id="question"
              placeholder="Example: What are the obligations of a Data Fiduciary under the DPDP Act?"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              rows={4}
              disabled={loading}
            />

            <div className="form-footer">
              <span>Answers are grounded in your legal document library.</span>

              <button type="submit" disabled={loading}>
                {loading ? "Researching..." : "Research Question →"}
              </button>
            </div>
          </form>

          {error && (
            <div className="error-message">
              <strong>Research error</strong>
              <p>{error}</p>
            </div>
          )}

          {loading && (
            <div className="loading-card">
              <div className="loader"></div>
              <div>
                <strong>Researching legal sources...</strong>
                <p>Retrieving relevant provisions and generating an answer.</p>
              </div>
            </div>
          )}

          {answer && (
            <section className="results-section">
              <div className="results-heading">
                <div>
                  <div className="eyebrow">RESEARCH RESULT</div>
                  <h2>Research Answer</h2>
                </div>
                <span className="result-status">Completed</span>
              </div>

              <div className="answer-card">
                <div className="answer-label">
                  <span className="answer-icon">✦</span>
                  AI-GENERATED LEGAL RESEARCH
                </div>
              </div>

                <div className="answer-text">
                  <ReactMarkdown remarkPlugins={[remarkGfm]}>
                    {answer}
                  </ReactMarkdown>
              </div>

              <div className="sources-heading">
                <div>
                  <h2>Source References</h2>
                  <p>
                    {sources.length} source
                    {sources.length === 1 ? "" : "s"} retrieved from your
                    legal library.
                  </p>
                </div>
              </div>

              <div className="source-list">
                {sources.map((source) => (
                  <div className="source-card" key={source.source_id}>
                    <div className="source-main">
                      <div className="source-icon">▤</div>

                      <div className="source-details">
                        <h3>{source.document}</h3>
                        <p>
                          {source.node_type === "schedule"
                            ? source.title
                            : `${source.node_type === "rule" ? "Rule" : "Section"} ${source.section_number}`}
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
                            expandedSource === source.source_id
                              ? null
                              : source.source_id
                          )
                        }
                      >
                        {expandedSource === source.source_id
                          ? "Hide"
                          : "View source"}
                      </button>
                    </div>

                    {expandedSource === source.source_id && (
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
            provided for informational purposes. Verify the original
            legislation, amendments and commencement notifications before
            relying on any legal interpretation.
          </footer>
        </section>
      </main>
    </div>
  );
}

export default App;
