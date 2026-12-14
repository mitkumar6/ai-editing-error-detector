import streamlit as st


def apply_theme():
    st.markdown(
        """
    <style>
    .stApp {
        background:
            radial-gradient(circle at 85% 0%, rgba(16, 185, 129, 0.17), transparent 36%),
            radial-gradient(circle at 12% 20%, rgba(56, 189, 248, 0.13), transparent 38%),
            #080d1b;
        color: var(--text);
    }

    [data-testid="stHeader"] { background: rgba(8, 13, 27, 0.8); }
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #101a33 0%, #0c1428 100%);
        border-right: 1px solid var(--border);
    }

    [data-testid="stSidebar"] * { color: #e8efff; }
    h1, h2, h3 { color: #f6f9ff !important; }
    p, label, .stMarkdown { color: #c5d2e8; }

    .hero {
        padding: 24px 28px;
        border: 1px solid var(--border);
        border-radius: 22px;
        background: linear-gradient(135deg, rgba(16, 185, 129, 0.17), rgba(124, 58, 237, 0.22)),
                    rgba(17, 26, 49, 0.88);
        margin: 4px 0 22px 0;
    }
    </style>
    """,
        unsafe_allow_html=True,
    )


def show_hero(kicker, title, subtitle):
    st.markdown(
        f'<div class="hero"><div class="hero-kicker">{kicker}</div>'
        f'<div class="hero-title">{title}</div>'
        f'<div class="hero-sub">{subtitle}</div></div>',
        unsafe_allow_html=True,
    )

# ---------- Dashboard ----------
