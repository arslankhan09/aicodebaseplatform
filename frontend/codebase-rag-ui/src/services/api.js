const API_BASE_URL =
  import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

const TOKEN_KEY = "codebase_access_token";
const USER_KEY = "codebase_user";

function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

function saveToken(token) {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearAuth() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

export function isAuthenticated() {
  return Boolean(getToken());
}

export function getStoredUser() {
  try {
    return JSON.parse(localStorage.getItem(USER_KEY) || "null");
  } catch {
    return null;
  }
}

async function request(path, options = {}) {
  const token = getToken();

  const headers = {
    Accept: "application/json",
    ...(options.body instanceof FormData
      ? {}
      : { "Content-Type": "application/json" }),
    ...(options.headers || {}),
  };

  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
  });

  const contentType = response.headers.get("content-type") || "";
  const data = contentType.includes("application/json")
    ? await response.json()
    : await response.text();

  if (!response.ok) {
    let detailStr = data;
    if (typeof data === "object") {
      if (Array.isArray(data?.detail)) {
        // FastAPI validation errors return detail as an array of objects
        detailStr = data.detail.map((e) => e.msg || JSON.stringify(e)).join(", ");
      } else {
        const extracted = data?.detail || data?.message || data;
        detailStr = typeof extracted === "string" ? extracted : JSON.stringify(extracted);
      }
    }

    if (response.status === 401) {
      clearAuth();
    }

    throw new Error(detailStr || `Request failed with status ${response.status}`);
  }

  return data;
}

function extractToken(data) {
  return (
    data?.access_token ||
    data?.token ||
    data?.jwt ||
    data?.data?.access_token ||
    null
  );
}

export async function registerUser({ username, email, password }) {
  const data = await request("/api/auth/register", {
    method: "POST",
    body: JSON.stringify({
      username,
      email,
      password,
    }),
  });

  return data;
}

export async function loginUser({ email, password }) {
  const data = await request("/api/auth/login", {
    method: "POST",
    body: JSON.stringify({
      email,
      password,
    }),
  });

  const token = extractToken(data);

  if (!token) {
    throw new Error(
      "Login succeeded but no access token was returned by the API."
    );
  }

  saveToken(token);

  const user = data?.user || data?.data?.user || null;
  if (user) {
    localStorage.setItem(USER_KEY, JSON.stringify(user));
  }

  return data;
}

export async function getCurrentUser() {
  const data = await request("/api/auth/me", {
    method: "GET",
  });

  const user = data?.user || data;
  localStorage.setItem(USER_KEY, JSON.stringify(user));

  return user;
}

/*
  These two functions expect the following backend endpoints:

  GET  /api/repositories
  POST /api/codebase/chat

  If your backend uses different paths, change only these functions.
*/

export async function getRepositories() {
  const data = await request("/api/repositories", {
    method: "GET",
  });

  if (Array.isArray(data)) return data;
  return data?.repositories || data?.data || [];
}

export async function askCodebaseQuestion({ repositoryId, question }) {
  return request("/api/codebase/chat", {
    method: "POST",
    body: JSON.stringify({
      repository_id: repositoryId,
      question,
    }),
  });
}
