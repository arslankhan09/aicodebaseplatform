import {
    useEffect,
    useState,
} from "react";

import Navbar from "../components/Navbar";
import Sidebar from "../components/Sidebar";

import {
    getCurrentUser,
} from "../services/api";


function Dashboard() {
    const [user, setUser] =
        useState(null);

    const [loading, setLoading] =
        useState(true);

    const [error, setError] =
        useState("");


    useEffect(() => {

        async function loadUser() {
            try {
                const data =
                    await getCurrentUser();

                setUser(data);

            } catch (error) {
                setError(error.message);

            } finally {
                setLoading(false);
            }
        }

        loadUser();

    }, []);


    return (
        <div>

            <Navbar />

            <div
                style={{
                    display: "flex",
                }}
            >

                <Sidebar />

                <main
                    style={{
                        flex: 1,
                        padding: "40px",
                        background: "#f9fafb",
                    }}
                >

                    <h1>
                        Dashboard
                    </h1>

                    {loading && (
                        <p>
                            Loading user...
                        </p>
                    )}

                    {error && (
                        <p
                            style={{
                                color: "red",
                            }}
                        >
                            {error}
                        </p>
                    )}

                    {user && (
                        <div
                            style={{
                                marginTop: "25px",
                                padding: "25px",
                                background: "white",
                                borderRadius: "10px",
                                boxShadow:
                                    "0 4px 15px rgba(0,0,0,0.05)",
                            }}
                        >

                            <h2>
                                Welcome, {user.username}
                            </h2>

                            <p>
                                Email: {user.email}
                            </p>

                            <p>
                                User ID: {user.id}
                            </p>

                        </div>
                    )}

                    <div
                        style={{
                            marginTop: "30px",
                            display: "grid",
                            gridTemplateColumns:
                                "repeat(3, 1fr)",
                            gap: "20px",
                        }}
                    >

                        <DashboardCard
                            title="Code Search"
                            description="Search your code using semantic vector retrieval."
                        />

                        <DashboardCard
                            title="RAG Assistant"
                            description="Ask questions about your codebase."
                        />

                        <DashboardCard
                            title="Repositories"
                            description="Manage indexed repositories."
                        />

                    </div>

                </main>

            </div>

        </div>
    );
}


function DashboardCard({
    title,
    description,
}) {

    return (
        <div
            style={{
                background: "white",
                padding: "25px",
                borderRadius: "10px",
                boxShadow:
                    "0 4px 15px rgba(0,0,0,0.05)",
            }}
        >

            <h3>
                {title}
            </h3>

            <p>
                {description}
            </p>

        </div>
    );
}


export default Dashboard;