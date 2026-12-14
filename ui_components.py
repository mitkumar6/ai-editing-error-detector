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
    .hero-kicker {
        color: #a5b4fc;
        font-size: 0.76rem;
        font-weight: 700;
        letter-spacing: 0.14em;
    }
    .hero-title {
        margin: 10px 0;
        color: #f8fafc;
        font-size: clamp(2rem, 4vw, 3rem);
        font-weight: 800;
        line-height: 1.12;
        overflow-wrap: anywhere;
    }
    .hero-sub {
        color: #cbd5e1;
        font-size: 1rem;
        line-height: 1.55;
    }

    @media (max-width: 760px) {
        [data-testid="stMainBlockContainer"] {
            padding: 1.25rem 1rem 3rem;
        }

        [data-testid="stHorizontalBlock"] {
            flex-direction: column !important;
            align-items: stretch;
            gap: 1rem;
        }

        [data-testid="column"] {
            flex: 1 1 100% !important;
            width: 100% !important;
            max-width: 100% !important;
            min-width: 0 !important;
        }

        .hero {
            padding: 20px 18px;
            border-radius: 16px;
            margin-bottom: 16px;
        }
        .hero-kicker {
            font-size: 0.68rem;
            letter-spacing: 0.1em;
            overflow-wrap: anywhere;
        }
        .hero-title {
            font-size: clamp(1.7rem, 8vw, 2.4rem);
        }
        .hero-sub {
            font-size: 0.95rem;
        }

        [data-testid="stMetric"] {
            min-width: 0;
            overflow-wrap: anywhere;
        }
        [data-testid="stMetricValue"] {
            font-size: 1.5rem;
        }
        [data-testid="stDataFrame"],
        [data-testid="stTable"] {
            max-width: 100%;
            overflow-x: auto;
        }
        [data-testid="stImage"],
        [data-testid="stVideo"] {
            max-width: 100%;
        }
        [data-testid="stFileUploaderDropzone"] {
            padding: 0.75rem;
        }
        [data-testid="stWidgetLabel"] {
            overflow-wrap: anywhere;
        }
        [data-testid="stButton"] > button,
        [data-testid="stFormSubmitButton"] > button {
            min-height: 2.75rem;
            white-space: normal;
        }
        [role="radiogroup"] {
            flex-wrap: wrap;
            gap: 0.5rem;
        }
        input,
        textarea {
            font-size: 16px !important;
        }
        pre,
        code {
            max-width: 100%;
            overflow-x: auto;
        }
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
