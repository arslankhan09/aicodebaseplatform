import { useState } from "react";

import {
    Link,
    useNavigate,
} from "react-router-dom";

import { loginUser } from "../services/api";


function Login() {
    const navigate = useNavigate();

    const [email, setEmail] =
        useState("");

    const [password, setPassword] =
        useState("");

    const [error, setError] =
        useState("");

    const [loading, setLoading] =
        useState(false);


    const handleSubmit = async (event) => {
        event.preventDefault();

        setError("");
        setLoading(true);

        try {
            const data = await loginUser(
                email,
                password
            );

            localStorage.setItem(
                "access_token",
                data.access_token
            );

            navigate("/dashboard");

        } catch (error) {
            setError(error.message);

        } finally {
            setLoading(false);
        }
    };


    return (
        <div style={pageStyle}>

            <form
                onSubmit={handleSubmit}
                style={formStyle}
            >

                <h1>
                    Login
                </h1>

                <p>
                    Login to your Codebase AI account.
                </p>

                {error && (
                    <div style={errorStyle}>
                        {error}
                    </div>
                )}

                <input
                    type="email"
                    placeholder="Email"
                    value={email}
                    onChange={(event) =>
                        setEmail(event.target.value)
                    }
                    required
                    style={inputStyle}
                />

                <input
                    type="password"
                    placeholder="Password"
                    value={password}
                    onChange={(event) =>
                        setPassword(event.target.value)
                    }
                    required
                    style={inputStyle}
                />

                <button
                    type="submit"
                    disabled={loading}
                    style={buttonStyle}
                >
                    {loading
                        ? "Logging in..."
                        : "Login"}
                </button>

                <p>
                    Don't have an account?{" "}

                    <Link to="/register">
                        Register
                    </Link>
                </p>

            </form>

        </div>
    );
}


const pageStyle = {
    minHeight: "100vh",
    background: "#f3f4f6",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
};


const formStyle = {
    width: "380px",
    background: "white",
    padding: "35px",
    borderRadius: "12px",
    boxShadow:
        "0 10px 30px rgba(0,0,0,0.1)",
    display: "flex",
    flexDirection: "column",
    gap: "18px",
};


const inputStyle = {
    padding: "13px",
    border: "1px solid #d1d5db",
    borderRadius: "6px",
    fontSize: "15px",
};


const buttonStyle = {
    padding: "13px",
    background: "#2563eb",
    color: "white",
    border: "none",
    borderRadius: "6px",
    cursor: "pointer",
};


const errorStyle = {
    padding: "10px",
    background: "#fee2e2",
    color: "#991b1b",
    borderRadius: "6px",
};


export default Login;