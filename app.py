import random
import streamlit as st

from ui_common import (
    inject_global_styles,
    render_navbar,
    render_hero,
    render_card_carousel,
)

st.set_page_config(
    page_title="CarbonLens",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Apply the full-width layout before rendering any visible Streamlit blocks.
inject_global_styles(hide_sidebar=True)

# ==========================================
# 1. ONLY RUN LOADER ONCE PER SESSION
# ==========================================
if "has_loaded" not in st.session_state:
    st.markdown(
        """
        <style>
        /*
        The splash screen itself is fixed, but Streamlit normally creates
        a document-flow wrapper around every st.markdown() call.

        This selector collapses the wrapper containing the splash screen,
        preventing it from creating an empty band above the hero.
        */
        [data-testid="stElementContainer"]:has(.splash-screen),
        [data-testid="element-container"]:has(.splash-screen) {
            height: 0 !important;
            min-height: 0 !important;
            margin: 0 !important;
            padding: 0 !important;
            overflow: visible !important;
        }

        .splash-screen {
            position: fixed;
            inset: 0;

            width: 100vw;
            height: 100vh;
            height: 100svh;

            margin: 0;
            padding: 0;

            background-color: #0E1117;
            z-index: 999999;

            display: flex;
            flex-direction: column;
            justify-content: center;
            align-items: center;

            animation: fadeOutSplash 0.5s ease-in-out forwards;
            animation-delay: 2s;
        }

        @keyframes fadeOutSplash {
            0% {
                opacity: 1;
                visibility: visible;
            }

            100% {
                opacity: 0;
                visibility: hidden;
                pointer-events: none;
            }
        }

        .loader-leaf {
            width: 50px;
            height: 50px;

            margin-bottom: 20px;

            background-color: #4CAF50;
            border-radius: 0 80% 0 80%;

            animation: pulse 1.5s infinite ease-in-out;
        }

        @keyframes pulse {
            0% {
                transform: scale(0.8);
                opacity: 0.5;
            }

            50% {
                transform: scale(1.2);
                opacity: 1;
            }

            100% {
                transform: scale(0.8);
                opacity: 0.5;
            }
        }

        .loading-text {
            font-family: 'Anta', sans-serif;
            font-size: 1.4rem;
            font-weight: 700;
            
            /* The Green-to-Blue Gradient */
            background: linear-gradient(90deg, #4CAF50, #2196F3);
            
            /* Clip the background to the text and make the text transparent */
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            background-clip: text;
            color: transparent;
        }
        </style>

        <div class="splash-screen">
            <div class="loader-leaf"></div>
            <div class="loading-text">
                Initiating Carbon Litmus...
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.session_state.has_loaded = True


# ==========================================
# 2. NAVBAR AND FULL-SCREEN HERO
# ==========================================
render_navbar()

render_hero(
    tags=["Screening Tool", "Verifier", "Data Management"], # <--- THREE TAGS HERE!
    headline="Advancing Climate-Positive Carbon Capture",
    subheadline=(
        "Compare countries and adsorbent materials, adjust life-cycle "
        "assumptions, and instantly see whether a carbon capture project "
        "is climate-positive."
    ),
)


# ==========================================
# 3. QUICK LINKS
# ==========================================
st.write("")

render_card_carousel(
    section_title="Our Features",
    cards=[
        {"image": "cal.png", "title": "Emission Calculator",
         "description": "Compare countries and adsorbent materials, and instantly see whether a capture project is climate-positive.",
         "link": "pages/1_Emission_Calculation.py", "link_text": "Open tool"},
        {"image": "prof.png", "title": "Professional Consultant",
         "description": "Get expert guidance on carbon reduction claims and how to make them audit-ready.",
         "link": "pages/2_Professional_Consultant.py", "link_text": "Get support"},
        {"image": "learn.png", "title": "About Us",
         "description": "Why CarbonLitmus exists, and how we're positioning against greenwashed carbon accounting.",
         "link": "pages/4_About_Us.py", "link_text": "Learn more"},
    ],
)


# ==========================================
# 4. CONTINUOUS BLOWING LEAF ANIMATION
# ==========================================
leaf_colors = [
    "#4CAF50",
    "#00BFA5",
    "#81C784",
    "#AED581",
    "#FFD54F",
    "#FF8A65",
]

css = """
<style>
/*
Collapse the Streamlit wrapper containing the decorative leaves.
This prevents another invisible block from affecting page spacing.
*/
[data-testid="stElementContainer"]:has(.minimal-leaf),
[data-testid="element-container"]:has(.minimal-leaf) {
    height: 0 !important;
    min-height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
    overflow: visible !important;
}

.minimal-leaf {
    position: fixed;
    left: -50px;

    border-radius: 0 80% 0 80%;

    pointer-events: none;
    z-index: 9999;
    opacity: 0;
}

@keyframes blowPath1 {
    0% {
        transform: translate(-50px, 0) rotate(0deg);
        opacity: 0;
    }

    15% {
        opacity: 0.8;
    }

    85% {
        opacity: 0.8;
    }

    100% {
        transform: translate(100vw, -120px) rotate(540deg);
        opacity: 0;
    }
}

@keyframes blowPath2 {
    0% {
        transform: translate(-50px, 0) rotate(0deg);
        opacity: 0;
    }

    20% {
        opacity: 0.9;
    }

    80% {
        opacity: 0.9;
    }

    100% {
        transform: translate(100vw, 150px) rotate(-720deg);
        opacity: 0;
    }
}

@keyframes blowPath3 {
    0% {
        transform: translate(-50px, 0) rotate(0deg);
        opacity: 0;
    }

    10% {
        opacity: 0.7;
    }

    90% {
        opacity: 0.7;
    }

    100% {
        transform: translate(100vw, -250px) rotate(360deg);
        opacity: 0;
    }
}
</style>
"""

num_leaves = 5
leaves_html = ""

for _ in range(num_leaves):
    color = random.choice(leaf_colors)
    size = random.randint(15, 35)
    bottom_start = random.randint(10, 80)
    duration = random.uniform(8.0, 18.0)
    delay = random.uniform(0.0, 10.0)
    path = random.choice(
        [
            "blowPath1",
            "blowPath2",
            "blowPath3",
        ]
    )

    leaves_html += (
        f'<div class="minimal-leaf" '
        f'style="'
        f'background-color:{color};'
        f'width:{size}px;'
        f'height:{size}px;'
        f'bottom:{bottom_start}%;'
        f'animation:{path} {duration:.2f}s linear infinite {delay:.2f}s;'
        f'"></div>'
    )

st.markdown(
    css + leaves_html,
    unsafe_allow_html=True,
)