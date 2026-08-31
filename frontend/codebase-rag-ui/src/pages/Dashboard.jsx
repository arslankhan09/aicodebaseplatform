import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import Navbar from "../components/Navbar";
import Sidebar from "../components/Sidebar";
import { getRepositories, getStoredUser } from "../services/api";

export default function Dashboard() {
  const navigate = useNavigate();
  const user = getStoredUser();

  const [repositories, setRepositories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    async function loadRepositories() {
      try {
        setLoading(true);
        const data = await getRepositories();
        setRepositories(data);
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    }

    loadRepositories();
  }, []);

  return (
    <div className="app-shell">
      <Sidebar />

      <main className="main-content">
        <Navbar />

        <section className="page-content">
          <div className="welcome-row">
            <div>
              <span className="eyebrow">DASHBOARD</span>
              <h1>Welcome back{user?.name ? `, ${user.name}` : ""}</h1>
              <p>Understand your repositories using natural language.</p>
            </div>

            <button
              className="primary-button compact"
              onClick={() => navigate("/chat")}
            >
              Open Codebase Chat →
            </button>
          </div>

          <div className="stats-grid">
            <div className="stat-card">
              <span className="stat-label">Repositories</span>
              <strong>{repositories.length}</strong>
              <span className="stat-description">Available to query</span>
            </div>

            <div className="stat-card">
              <span className="stat-label">RAG</span>
              <strong>Active</strong>
              <span className="stat-description">Vector retrieval ready</span>
            </div>

            <div className="stat-card">
              <span className="stat-label">Authentication</span>
              <strong>JWT</strong>
              <span className="stat-description">Protected workspace</span>
            </div>
          </div>

          <div className="section-card">
            <div className="section-header">
              <div>
                <h2>Repositories</h2>
                <p>Repositories available through your API.</p>
              </div>
            </div>

            {loading && <div className="empty-state">Loading repositories...</div>}

            {!loading && error && (
              <div className="error-box">
                {error}
                <br />
                <small>
                  Make sure your FastAPI GET /api/repositories endpoint exists.
                </small>
              </div>
            )}

            {!loading && !error && repositories.length === 0 && (
              <div className="empty-state">
                <div className="empty-icon">⌘</div>
                <h3>No repositories found</h3>
                <p>
                  Connect a repository through your backend, then return here.
                </p>
              </div>
            )}

            {!loading && !error && repositories.length > 0 && (
              <div className="repository-grid">
                {repositories.map((repo, index) => {
                  const id = repo.id ?? repo.repository_id ?? index;
                  const name =
                    repo.name ||
                    repo.repository ||
                    repo.full_name ||
                    `Repository ${index + 1}`;

                  return (
                    <button
                      key={id}
                      className="repository-card"
                      onClick={() =>
                        navigate(`/chat?repository=${encodeURIComponent(id)}`)
                      }
                    >
                      <div className="repo-icon">&lt;/&gt;</div>
                      <div>
                        <strong>{name}</strong>
                        <span>
                          {repo.description || "Ask AI about this codebase"}
                        </span>
                      </div>
                      <span className="repo-arrow">→</span>
                    </button>
                  );
                })}
              </div>
            )}
          </div>
        </section>
      </main>
    </div>
  );
}
