const API_URL =
    import.meta.env.VITE_API_URL ||
    "http://127.0.0.1:8000";

const TOKEN_KEY = "access_token";
const USER_KEY = "codebase_user";

// ============================================================
// Helper: Get JWT token
// ============================================================

function getToken() {
    return localStorage.getItem(TOKEN_KEY);
}

// ============================================================
// Helper: Save JWT token
// ============================================================

function saveToken(token) {
    localStorage.setItem(TOKEN_KEY, token);
}

// ============================================================
// Helper: Clear authentication
// ============================================================

export function clearAuth() {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
}

// ============================================================
// Helper: Generic API request
// ============================================================

async function request(path, options = {}) {
    const token = getToken();

    const headers = {
        Accept: "application/json",
        "Content-Type": "application/json",
        ...(options.headers || {}),
    };

    // Add JWT automatically
    if (token) {
        headers.Authorization = `Bearer ${token}`;
    }

    const response = await fetch(
        `${API_URL}${path}`,
        {
            ...options,
            headers,
        }
    );

    // Try to parse JSON
    let data;

    try {
        data = await response.json();
    } catch {
        data = null;
    }

    // Handle errors
    if (!response.ok) {

        let message = "Request failed.";

        if (data?.detail) {

            // FastAPI validation error
            if (Array.isArray(data.detail)) {
                message = data.detail
                    .map((error) => error.msg)
                    .join(", ");
            } else {
                message = data.detail;
            }
        }

        // If token expired / unauthorized
        if (response.status === 401) {
            clearAuth();
        }

        throw new Error(message);
    }

    return data;
}

// ============================================================
// REGISTER
// POST /api/auth/register
// ============================================================

export async function registerUser(
    username,
    email,
    password
) {
    return request(
        "/api/auth/register",
        {
            method: "POST",

            body: JSON.stringify({
                username,
                email,
                password,
            }),
        }
    );
}

// ============================================================
// LOGIN
// POST /api/auth/login
// ============================================================

export async function loginUser(
    email,
    password
) {

    const data = await request(
        "/api/auth/login",
        {
            method: "POST",

            body: JSON.stringify({
                email,
                password,
            }),
        }
    );

    // ========================================================
    // Extract JWT
    // ========================================================

    const token =
        data?.access_token ||
        data?.token ||
        data?.jwt;

    if (!token) {
        throw new Error(
            "Login succeeded but no access token was returned."
        );
    }

    // Save JWT
    saveToken(token);

    // ========================================================
    // Save user if backend returns it
    // ========================================================

    const user =
        data?.user ||
        null;

    if (user) {
        localStorage.setItem(
            USER_KEY,
            JSON.stringify(user)
        );
    }

    return data;
}

// ============================================================
// CURRENT USER
// GET /api/auth/me
// ============================================================

export async function getCurrentUser() {

    const data = await request(
        "/api/auth/me",
        {
            method: "GET",
        }
    );

    const user =
        data?.user ||
        data;

    if (user) {
        localStorage.setItem(
            USER_KEY,
            JSON.stringify(user)
        );
    }

    return user;
}

// ============================================================
// Get stored user
// ============================================================

export function getStoredUser() {

    try {

        return JSON.parse(
            localStorage.getItem(USER_KEY) ||
            "null"
        );

    } catch {
        return null;
    }
}

// ============================================================
// Check authentication
// ============================================================

export function isAuthenticated() {
    return Boolean(getToken());
}

// ============================================================
// LOGOUT
// ============================================================

export function logoutUser() {
    clearAuth();
}

// ============================================================
// CODEBASE RAG CHAT
// POST /api/chat
// ============================================================

export async function askCodebase(question) {

    if (!question?.trim()) {
        throw new Error(
            "Question cannot be empty."
        );
    }

    return request(
        "/api/chat",
        {
            method: "POST",

            body: JSON.stringify({
                question: question.trim(),
            }),
        }
    );
}