import { useState } from "react";

import Navbar from "../components/Navbar";
import Sidebar from "../components/Sidebar";

import {
    askCodebase,
} from "../services/api";


function CodebaseChat() {
    const [question, setQuestion] =
        useState("");

    const [answer, setAnswer] =
        useState("");

    const [sources, setSources] =
        useState([]);

    const [loading, setLoading] =
        useState(false);

    const [error, setError] =
        useState("");


    const handleSubmit = async (event) => {
        event.preventDefault();

        if (!question.trim()) {
            return;
        }

        setLoading(true);
        setError("");
        setAnswer("");
        setSources([]);

        try {

            const data = await askCodebase(
                question
            );

            setAnswer(
                data.answer || ""
            );

            setSources(
                data.sources || []
            );

        } catch (error) {

            setError(error.message);

        } finally {

            setLoading(false);
        }
    };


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
                        minHeight:
                            "calc(100vh - 60px)",
                    }}
                >

                    <h1>
                        Codebase RAG Assistant
                    </h1>

                    <p>
                        Ask questions about your
                        indexed source code.
                    </p>


                    <form
                        onSubmit={handleSubmit}
                        style={{
                            marginTop: "30px",
                        }}
                    >

                        <textarea
                            value={question}
                            onChange={(event) =>
                                setQuestion(
                                    event.target.value
                                )
                            }
                            placeholder="Example: How is audio converted to text?"
                            rows="4"
                            style={{
                                width: "100%",
                                padding: "15px",
                                border:
                                    "1px solid #d1d5db",
                                borderRadius: "8px",
                                resize: "vertical",
                                fontSize: "15px",
                            }}
                        />

                        <button
                            type="submit"
                            disabled={loading}
                            style={{
                                marginTop: "15px",
                                padding: "12px 25px",
                                border: "none",
                                borderRadius: "7px",
                                background: "#2563eb",
                                color: "white",
                                cursor: "pointer",
                            }}
                        >

                            {loading
                                ? "Searching..."
                                : "Ask Codebase"}

                        </button>

                    </form>


                    {error && (
                        <div
                            style={{
                                marginTop: "25px",
                                padding: "15px",
                                background: "#fee2e2",
                                color: "#991b1b",
                                borderRadius: "8px",
                            }}
                        >
                            {error}
                        </div>
                    )}


                    {answer && (
                        <section
                            style={{
                                marginTop: "35px",
                                background: "white",
                                padding: "25px",
                                borderRadius: "10px",
                            }}
                        >

                            <h2>
                                Answer
                            </h2>

                            <div
                                style={{
                                    whiteSpace: "pre-wrap",
                                    lineHeight: "1.7",
                                }}
                            >
                                {answer}
                            </div>

                        </section>
                    )}


                    {sources.length > 0 && (
                        <section
                            style={{
                                marginTop: "25px",
                            }}
                        >

                            <h2>
                                Sources
                            </h2>

                            {sources.map(
                                (source, index) => (

                                    <div
                                        key={
                                            source.chunk_id ||
                                            index
                                        }
                                        style={{
                                            background: "white",
                                            padding: "18px",
                                            marginBottom: "12px",
                                            borderRadius: "8px",
                                            border:
                                                "1px solid #e5e7eb",
                                        }}
                                    >

                                        <strong>
                                            {source.file_name}
                                        </strong>

                                        <p>
                                            Repository:{" "}
                                            {source.repository}
                                        </p>

                                        <p>
                                            Lines:{" "}
                                            {source.start_line}
                                            {" - "}
                                            {source.end_line}
                                        </p>

                                        {source.distance !==
                                            undefined && (
                                                <p>
                                                    Vector distance:{" "}
                                                    {Number(
                                                        source.distance
                                                    ).toFixed(4)}
                                                </p>
                                            )}

                                    </div>

                                )
                            )}

                        </section>
                    )}

                </main>

            </div>

        </div>
    );
}


export default CodebaseChat;