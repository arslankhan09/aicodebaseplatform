import { useNavigate } from "react-router-dom";


function Navbar() {
    const navigate = useNavigate();

    const handleLogout = () => {
        localStorage.removeItem("access_token");

        navigate("/login");
    };


    return (
        <nav
            style={{
                height: "60px",
                background: "#111827",
                color: "white",
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                padding: "0 30px",
            }}
        >
            <h2>
                Codebase AI
            </h2>

            <button
                onClick={handleLogout}
                style={{
                    background: "#2563eb",
                    color: "white",
                    border: "none",
                    padding: "10px 18px",
                    borderRadius: "6px",
                    cursor: "pointer",
                }}
            >
                Logout
            </button>
        </nav>
    );
}


export default Navbar;
