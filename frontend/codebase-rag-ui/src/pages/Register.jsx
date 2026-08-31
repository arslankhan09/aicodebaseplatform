import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { registerUser } from "../services/api";

export default function Register() {
  const navigate = useNavigate();

  const [form, setForm] = useState({
    username: "",
    email: "",
    password: "",
    confirmPassword: "",
  });

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  function updateField(event) {
    setForm((current) => ({
      ...current,
      [event.target.name]: event.target.value,
    }));
  }

  async function handleSubmit(event) {
    event.preventDefault();

    setError("");
    setSuccess("");

    // Validate username
    if (!form.username.trim()) {
      setError("Username is required.");
      return;
    }

    // Validate email
    if (!form.email.trim()) {
      setError("Email is required.");
      return;
    }

    // Validate password
    if (!form.password) {
      setError("Password is required.");
      return;
    }

    if (form.password.length < 6) {
      setError("Password must contain at least 6 characters.");
      return;
    }

    // Validate confirm password
    if (form.password !== form.confirmPassword) {
      setError("Passwords do not match.");
      return;
    }

    try {
      setLoading(true);

      await registerUser({
        username: form.username,
        email: form.email,
        password: form.password,
      });

      setSuccess(
        "Account created successfully. Redirecting to login..."
      );

      setTimeout(() => {
        navigate("/login");
      }, 1000);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="auth-page">
      <div className="auth-panel">

        {/* Brand */}
        <div className="auth-brand">
          <div className="brand-mark large">
            &lt;/&gt;
          </div>

          <div>
            <strong>Codebase AI</strong>
            <span>Intelligence Platform</span>
          </div>
        </div>

        {/* Register Card */}
        <div className="auth-card">

          <div className="auth-heading">
            <span className="eyebrow">
              GET STARTED
            </span>

            <h1>Create your account</h1>

            <p>
              Connect your repositories and start asking questions.
            </p>
          </div>

          {/* Error */}
          {error && (
            <div className="error-box">
              {error}
            </div>
          )}

          {/* Success */}
          {success && (
            <div className="success-box">
              {success}
            </div>
          )}

          <form
            onSubmit={handleSubmit}
            className="form"
          >

            {/* Username */}
            <label>
              Username

              <input
                name="username"
                type="text"
                autoComplete="username"
                placeholder="Your username"
                value={form.username}
                onChange={updateField}
              />
            </label>

            {/* Email */}
            <label>
              Email

              <input
                name="email"
                type="email"
                autoComplete="email"
                placeholder="you@example.com"
                value={form.email}
                onChange={updateField}
              />
            </label>

            {/* Password */}
            <label>
              Password

              <input
                name="password"
                type="password"
                autoComplete="new-password"
                placeholder="At least 6 characters"
                value={form.password}
                onChange={updateField}
              />
            </label>

            {/* Confirm Password */}
            <label>
              Confirm password

              <input
                name="confirmPassword"
                type="password"
                autoComplete="new-password"
                placeholder="Repeat your password"
                value={form.confirmPassword}
                onChange={updateField}
              />
            </label>

            {/* Submit */}
            <button
              type="submit"
              className="primary-button"
              disabled={loading}
            >
              {loading
                ? "Creating account..."
                : "Create account"}
            </button>

          </form>

          <p className="auth-footer">
            Already have an account?{" "}
            <Link to="/login">
              Sign in
            </Link>
          </p>

        </div>
      </div>
    </div>
  );
}