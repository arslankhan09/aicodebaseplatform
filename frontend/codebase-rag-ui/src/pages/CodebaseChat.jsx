import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import Navbar from "../components/Navbar";
import Sidebar from "../components/Sidebar";
import { askCodebaseQuestion, getRepositories } from "../services/api";

function normalizeResponse(data) {
  const answer =
    data?.answer ||
    data?.response ||
    data?.result ||
    data?.message ||
    "The backend returned no answer.";

  const rawSources =
    data?.sources ||
    data?.source_files ||
    data?.retrieved_chunks ||
    data?.context ||
    [];

  const sources = Array.isArray(rawSources) ? rawSources : [];

  return { answer, sources };
}

export default function CodebaseChat() {
  const [searchParams] = useSearchParams();
  const initialRepository = searchParams.get("repository") || "";

  const [repositories, setRepositories] = useState([]);
  const [repositoryId, setRepositoryId] = useState(initialRepository);
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [loadingRepos, setLoadingRepos] = useState(true);
  const [loadingAnswer, setLoadingAnswer] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    async function load() {
      try {
        const data = await getRepositories();
        setRepositories(data);

        if (!initialRepository && data.length > 0) {
          setRepositoryId(
            String(data[0].id ?? data[0].repository_id ?? data[0].name)
          );
        }
      } catch (err) {
        setError(err.message);
      } finally {
        setLoadingRepos(false);
      }
    }

    load();
  }, [initialRepository]);

  const selectedRepository = useMemo(
    () =>
      repositories.find(
        (repo) =>
          String(repo.id ?? repo.repository_id ?? repo.name) ===
          String(repositoryId)
      ),
    [repositories, repositoryId]
  );

  async function submitQuestion(event) {
    event?.preventDefault();
    setError("");

    const trimmedQuestion = question.trim();

    if (!repositoryId) {
      setError("Please select a repository.");
      return;
    }

    if (!trimmedQuestion) {
      setError("Please enter a question.");
      return;
    }

    setMessages((current) => [
      ...current,
      {
        id: crypto.randomUUID(),
        role: "user",
        content: trimmedQuestion,
      },
    ]);

    setQuestion("");
    setLoadingAnswer(true);

    try {
      const data = await askCodebaseQuestion({
        repositoryId,
        question: trimmedQuestion,
      });

      const result = normalizeResponse(data);

      setMessages((current) => [
        ...current,
        {
          id: crypto.randomUUID(),
          role: "assistant",
          content: result.answer,
          sources: result.sources,
        },
      ]);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingAnswer(false);
    }
  }

  return (
    <div className="app-shell">
      <Sidebar />

      <main className="main-content">
        <Navbar title="Codebase Chat" />

        <section className="chat-page">
          <div className="chat-header">
            <div>
              <span className="eyebrow">RAG ASSISTANT</span>
              <h1>Ask your codebase</h1>
              <p>
                Retrieve relevant code, generate an answer, and inspect the
                source files behind it.
              </p>
            </div>

            <div className="repository-selector">
              <label>Repository</label>
              <select
                value={repositoryId}
                disabled={loadingRepos || loadingAnswer}
                onChange={(event) => setRepositoryId(event.target.value)}
              >
                <option value="">
                  {loadingRepos
                    ? "Loading..."
                    : repositories.length
                      ? "Select repository"
                      : "No repositories"}
                </option>

                {repositories.map((repo, index) => {
                  const id = repo.id ?? repo.repository_id ?? repo.name ?? index;
                  const name =
                    repo.name ||
                    repo.repository ||
                    repo.full_name ||
                    `Repository ${index + 1}`;

                  return (
                    <option key={id} value={String(id)}>
                      {name}
                    </option>
                  );
                })}
              </select>
            </div>
          </div>

          <div className="chat-layout">
            <div className="chat-card">
              <div className="messages">
                {messages.length === 0 && (
                  <div className="chat-empty">
                    <div className="empty-icon large-icon">⌘</div>
                    <h2>Start asking questions</h2>
                    <p>
                      Try questions such as:
                    </p>

                    <div className="suggestion-list">
                      <button
                        onClick={() =>
                          setQuestion("How is audio converted to text?")
                        }
                      >
                        How is audio converted to text?
                      </button>
                      <button
                        onClick={() =>
                          setQuestion("Which model is used for speech to text?")
                        }
                      >
                        Which model is used for speech to text?
                      </button>
                      <button
                        onClick={() =>
                          setQuestion("How is text converted to speech?")
                        }
                      >
                        How is text converted to speech?
                      </button>
                    </div>
                  </div>
                )}

                {messages.map((message) => (
                  <div
                    key={message.id}
                    className={`message ${message.role}`}
                  >
                    <div className="message-role">
                      {message.role === "user" ? "YOU" : "AI"}
                    </div>

                    <div className="message-content">
                      <div className="answer-text">{message.content}</div>

                      {message.sources?.length > 0 && (
                        <div className="sources">
                          <div className="sources-title">
                            Retrieved sources
                          </div>

                          {message.sources.map((source, index) => {
                            const fileName =
                              source.file_name ||
                              source.filename ||
                              source.file ||
                              source.path ||
                              `Source ${index + 1}`;

                            const start =
                              source.start_line ??
                              source.start ??
                              source.line_start;
                            const end =
                              source.end_line ??
                              source.end ??
                              source.line_end;

                            return (
                              <div className="source-card" key={index}>
                                <div>
                                  <strong>{fileName}</strong>
                                  <span>
                                    {start
                                      ? `Lines ${start}${end ? `-${end}` : ""}`
                                      : "Code source"}
                                  </span>
                                </div>

                                {source.distance !== undefined && (
                                  <span className="distance">
                                    {Number(source.distance).toFixed(4)}
                                  </span>
                                )}
                              </div>
                            );
                          })}
                        </div>
                      )}
                    </div>
                  </div>
                ))}

                {loadingAnswer && (
                  <div className="message assistant">
                    <div className="message-role">AI</div>
                    <div className="message-content thinking">
                      <span />
                      <span />
                      <span />
                      Searching your codebase...
                    </div>
                  </div>
                )}
              </div>

              {error && <div className="error-box chat-error">{error}</div>}

              <form className="chat-input-area" onSubmit={submitQuestion}>
                <textarea
                  value={question}
                  onChange={(event) => setQuestion(event.target.value)}
                  placeholder={
                    selectedRepository
                      ? `Ask ${selectedRepository.name || "this repository"} a question...`
                      : "Select a repository and ask a question..."
                  }
                  rows={3}
                  disabled={loadingAnswer}
                  onKeyDown={(event) => {
                    if (event.key === "Enter" && !event.shiftKey) {
                      event.preventDefault();
                      submitQuestion(event);
                    }
                  }}
                />

                <div className="chat-input-footer">
                  <span>Enter to send · Shift + Enter for new line</span>

                  <button
                    type="submit"
                    className="primary-button compact"
                    disabled={loadingAnswer || !question.trim()}
                  >
                    {loadingAnswer ? "Thinking..." : "Ask AI →"}
                  </button>
                </div>
              </form>
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}
