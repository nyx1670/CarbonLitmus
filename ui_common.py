"""
Shared UI building blocks used by every page: global styling, the top
navigation bar, and the homepage hero banner. Centralizing these here means
each page file only needs a couple of lines to get a consistent look
instead of copy-pasting CSS/markup everywhere.
"""

import base64
import re
import uuid
from pathlib import Path
import os
import streamlit as st
import streamlit.components.v1 as components
import time

ASSETS_DIR = Path(__file__).parent / "assets"
LOGO_PATH = ASSETS_DIR / "carbonLitmus_logo.png"
HERO_BG_PATH = ASSETS_DIR / "illust.png"

# Height reserved for the navbar; also used to push page content down
# so it isn't hidden underneath it. Keep these in sync.
HEADER_HEIGHT_PX = 0  # Streamlit's own toolbar (Deploy button, menu), pinned to its native size below
NAVBAR_HEIGHT_PX = 110
NAVBAR_TOP_PX = 16
NAVBAR_GAP_PX = 24
CONTENT_TOP_OFFSET_PX = NAVBAR_TOP_PX + NAVBAR_HEIGHT_PX + NAVBAR_GAP_PX

# (label shown in navbar, path to the page file relative to app.py)
# NOTE: "Contact" and "About Us" are rendered via raw HTML to allow CSS
# drop-down targeting without Streamlit container interference.
NAV_LINKS = [
    ("Products", "pages/0_Products.py"),
    ("Emission Calculation", "pages/1_Emission_Calculation.py"),
    ("Monthly Report", "pages/6_Monthly_Report.py"),
    ("Carbon Link", "pages/7_Carbon_Link.py"),
    ("Sell Carbon Credit", "pages/5_Sell_Carbon_Credit.py"),
]

# Column widths for the navbar. One entry per NAV_LINKS item, so adding a
# link no longer silently drops it: the old code zipped NAV_LINKS against
# exactly three hardcoded columns, and anything past the third disappeared.
NAV_LINK_WIDTHS = [1.0, 1.7, 1.3, 1.1, 1.4]

# Page FILE paths, not URLs. st.page_link needs the file so it can navigate
# inside the running session; a URL would reload the document and start a
# new session, which logs the user out.
ABOUT_US_PAGE = "pages/4_About_Us.py"
CONTACT_PAGE = "pages/3_Contact.py"
CONSULTANT_PAGE = "pages/2_Professional_Consultant.py"
ACCOUNT_PAGE = "pages/8_Account.py"

# Kept for anything still linking by URL.
ABOUT_US_TARGET = "/About_Us"
CONTACT_TARGET = "/Contact"
CONSULTANT_TARGET = "/Professional_Consultant"
ACCOUNT_TARGET = "/Account"

# Read straight from session state rather than importing ui_auth, so the
# navbar still renders on any page that has not wired up authentication.
_SESSION_USER_KEY = "auth_user"
_SESSION_NAME_KEY = "auth_display_name"

_NAVBAR_FIX_SCRIPT = """
<script>
(function() {
    function fixNavbar() {
        try {
            var doc = window.parent.document;
            if (!doc.getElementById('old-fix')) {
                var style = doc.createElement('style');
                style.id = 'old-fix';
                style.textContent = [
                    'header[data-testid="stHeader"] { display: none !important; visibility: hidden !important; height: 0 !important; overflow: hidden !important; }',
                    '[data-testid="stToolbar"], [data-testid="stDecoration"], [data-testid="stStatusWidget"] { display: none !important; visibility: hidden !important; height: 0 !important; overflow: hidden !important; }',
                    '[data-testid="stExpandSidebarButton"], [data-testid="stSidebarCollapseButton"], [data-testid="stSidebarCollapsedControl"] { display: none !important; visibility: hidden !important; height: 0 !important; width: 0 !important; overflow: hidden !important; }',
                    'span[data-testid="stIconMaterial"] { font-size: 0 !important; line-height: 0 !important; width: 0 !important; overflow: hidden !important; }'
                ].join('\\n');
                doc.head.appendChild(style);
            }
            var marker = doc.getElementById('carbonlens-navbar-marker');
            if (!marker) { return; }
            var blocks = doc.querySelectorAll('[data-testid="stHorizontalBlock"]');
            var target = null;
            for (var i = 0; i < blocks.length; i++) {
                var block = blocks[i];
                var relation = marker.compareDocumentPosition(block);
                if (relation & Node.DOCUMENT_POSITION_FOLLOWING) {
                    target = block;
                    break;
                }
            }
            var tagged = doc.querySelectorAll('.carbonlens-fixed-navbar');
            for (var j = 0; j < tagged.length; j++) {
                if (tagged[j] !== target) {
                    tagged[j].classList.remove('carbonlens-fixed-navbar');
                    tagged[j].__carbonlensHeightObserved = false;
                }
            }
            if (target) {
                target.classList.add('carbonlens-fixed-navbar');
            }
        } catch (e) {
            /* ignore */
        }
    }

    function killTopGap() {
        try {
            var doc = window.parent.document;
            var marker = doc.getElementById('carbonlens-navbar-marker');
            if (!marker) { return; }
            var el = marker;
            var hops = 0;
            while (el && el.tagName !== 'BODY' && hops < 12) {
                var cs = window.parent.getComputedStyle(el);
                var pt = parseFloat(cs.paddingTop) || 0;
                var mt = parseFloat(cs.marginTop) || 0;
                if (pt > 4) { el.style.setProperty('padding-top', '0px', 'important'); }
                if (mt > 4) { el.style.setProperty('margin-top', '0px', 'important'); }
                el = el.parentElement;
                hops++;
            }
        } catch (e) {
            /* ignore */
        }
    }

    function killIframeGaps() {
        try {
            var doc = window.parent.document;
            var iframes = doc.querySelectorAll('iframe');
            for (var i = 0; i < iframes.length; i++) {
                var el = iframes[i].closest('[data-testid="element-container"]');
                if (el) {
                    el.style.setProperty('margin', '0px', 'important');
                    el.style.setProperty('padding', '0px', 'important');
                    el.style.setProperty('line-height', '0', 'important');
                }
            }
        } catch (e) {
            /* ignore */
        }
    }

    function observeNavbarHeight() {
        try {
            var doc = window.parent.document;
            var navbar = doc.querySelector('.carbonlens-fixed-navbar');
            if (!navbar || navbar.__carbonlensHeightObserved) { return; }
            navbar.__carbonlensHeightObserved = true;

            function applyHeight() {
                var rect = navbar.getBoundingClientRect();
                var total = 16 + rect.height + 24;
                doc.documentElement.style.setProperty('--carbonlens-navbar-height', total + 'px');
            }

            var ticking = false;
            function scheduleApplyHeight() {
                if (ticking) { return; }
                ticking = true;
                window.parent.requestAnimationFrame(function() {
                    applyHeight();
                    ticking = false;
                });
            }

            applyHeight();
            if (window.parent.ResizeObserver) {
                var ro = new window.parent.ResizeObserver(function() { scheduleApplyHeight(); });
                ro.observe(navbar);
            }
            window.parent.addEventListener('resize', scheduleApplyHeight);
        } catch (e) {
            /* ignore */
        }
    }

    function runFixes() {
        fixNavbar();
        killTopGap();
        killIframeGaps();
        observeNavbarHeight();
    }

    runFixes();
    setTimeout(runFixes, 50);
    setTimeout(runFixes, 300);
    setTimeout(runFixes, 1000);
    setTimeout(runFixes, 2000);
    try {
        var doc = window.parent.document;
        if (!doc.__carbonlensNavbarObserver) {
            var observer = new MutationObserver(function() { runFixes(); });
            observer.observe(doc.body, { childList: true, subtree: true });
            doc.__carbonlensNavbarObserver = observer;
        }
    } catch (e) {
        /* ignore */
    }
})();
</script>
"""

_GTRANSLATE_SCRIPT = """
<script>
(function() {
    var doc = window.parent.document;
    
    if (!doc.getElementById('gtranslate-init')) {
        var initScript = doc.createElement('script');
        initScript.id = 'gtranslate-init';
        initScript.textContent = "function googleTranslateElementInit() { new google.translate.TranslateElement({pageLanguage: 'en', includedLanguages: 'en,ja,th', layout: google.translate.TranslateElement.InlineLayout.SIMPLE}, 'google_translate_element'); }";
        doc.head.appendChild(initScript);

        var script = doc.createElement('script');
        script.src = 'https://translate.google.com/translate_a/element.js?cb=googleTranslateElementInit';
        doc.head.appendChild(script);
    }

    if (!doc.getElementById('gtranslate-css')) {
        var style = doc.createElement('style');
        style.id = 'gtranslate-css';
        style.textContent = `
            .goog-te-banner-frame.skiptranslate, 
            iframe.goog-te-banner-frame,
            .VIpgJd-ZVi9od-ORHb-OEVmcd { 
                display: none !important; 
                visibility: hidden !important;
            }
            
            body { 
                top: 0px !important; 
                position: static !important; 
            }
            
            .goog-te-gadget-simple {
                background-color: transparent !important;
                border: none !important;
                padding: 0.45rem 0.8rem !important;
                border-radius: 20px !important;
                display: inline-flex !important;
                align-items: center !important;
                justify-content: center !important;
                cursor: pointer !important;
                transition: all 0.2s ease !important;
                box-sizing: border-box !important;
            }
            
            .goog-te-gadget-simple:hover {
                background-color: rgba(15, 23, 42, 0.75) !important;
            }
            
            .goog-te-gadget-simple span {
                display: none !important;
            }
            
            .goog-te-gadget-simple img {
                display: none !important;
            }
            
            .goog-te-gadget-simple:before {
                content: '' !important;
                width: 26px !important;
                height: 26px !important;
                display: block !important;
                background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%23FFFFFF' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Ccircle cx='12' cy='12' r='10'%3E%3C/circle%3E%3Cline x1='2' y1='12' x2='22' y2='12'%3E%3C/line%3E%3Cpath d='M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10z'%3E%3C/path%3E%3C/svg%3E") !important;
                background-size: contain !important;
                background-repeat: no-repeat !important;
                background-position: center !important;
                transition: transform 0.2s ease, opacity 0.2s ease !important;
            }

            .goog-te-gadget-simple:hover:before {
                transform: scale(1.12) !important;
            }
        `;
        doc.head.appendChild(style);
    }
})();
</script>
"""

def _b64(path: Path):
    if not path.exists():
        return None
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode()

# ---------------------------------------------------------------------------
# Global styling
# ---------------------------------------------------------------------------

def inject_global_styles(hide_sidebar: bool = False) -> None:
    sidebar_css = (
        '[data-testid="stSidebar"] { display: none !important; }'
        if hide_sidebar
        else ""
    )
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Noto+Serif:ital,wght@0,400;0,600;0,700;1,400&display=swap');
        @import url('https://fonts.googleapis.com/css2?family=Anta&family=Noto+Serif:wght@400;600;700&display=swap');
        
        html, body, [class*="css"] * {{ 
            font-size: 25px; 
            font-family: 'Noto Serif', sans-serif !important;
            color: #FFFFFF;
        }}

        /* Explicit dark background — reinforces the .streamlit/config.toml
           theme for the containers Streamlit itself paints directly. */
        html, body, .stApp,
        [data-testid="stAppViewContainer"],
        [data-testid="stMain"],
        section.main {{
            background-color: #0E1117 !important;
        }}

        /* Native Streamlit headings (st.title/header/subheader) otherwise
           inherit the body serif font above -- give them the same display
           font the homepage hero/carousel titles use, so heading style is
           consistent across the whole app, not just the homepage. */
        h1, h2, h3 {{
            font-family: 'Anta', sans-serif !important;
        }}
        h2 {{ font-size: 2.0rem !important; }}
        h3 {{ font-size: 1.5rem !important; }}
        p, li, label, span {{ font-size: 1.05rem; }}
        
        /* Force Streamlit input labels to change size and font cleanly */
        div[data-testid="stWidgetLabel"] p,
        label[data-baseweb="checkbox"] div,
        label[data-baseweb="radio"] div {{
            font-size: 24px !important;
            font-family: 'Anta', sans-serif !important;
            /* Was #5B7F45 -- a dark olive on a near-black page, about 4:1
               contrast, which reads as muddy grey. This lighter sage keeps
               the brand hue at roughly 9:1 against #0E1117. */
            color: #A7D88B !important;
            font-weight: 600 !important;
        }}

        /* ------------------------------------------------------------------
           DROPDOWNS AND POPOVERS

           The global `color: #FFFFFF` above applies to menus too, but
           BaseWeb paints its popover surfaces light -- which produced white
           text on a white background in every selectbox and in the data
           editor's cell dropdowns. Painting the surfaces dark fixes the
           pairing rather than fighting it rule by rule.
           ------------------------------------------------------------------ */
        div[data-baseweb="popover"],
        div[data-baseweb="menu"],
        div[data-baseweb="select"] ul,
        ul[role="listbox"] {{
            background-color: #1A1F2B !important;
            border: 1px solid #39465E !important;
        }}
        div[data-baseweb="popover"] *,
        div[data-baseweb="menu"] *,
        ul[role="listbox"] li,
        ul[role="listbox"] li * {{
            color: #F3F4F6 !important;
        }}
        ul[role="listbox"] li:hover,
        li[role="option"]:hover {{
            background-color: #2C3444 !important;
        }}
        li[role="option"][aria-selected="true"] {{
            background-color: #3F6B2E !important;
        }}

        /* The closed selectbox / multiselect control itself */
        div[data-baseweb="select"] > div {{
            background-color: #1A1F2B !important;
            border-color: #39465E !important;
        }}
        div[data-baseweb="select"] div,
        div[data-baseweb="select"] span,
        div[data-baseweb="select"] input {{
            color: #F3F4F6 !important;
        }}
        span[data-baseweb="tag"] {{
            background-color: #3F6B2E !important;
            color: #FFFFFF !important;
        }}

        /* Text inputs, number inputs and text areas */
        .stTextInput input, .stNumberInput input, .stTextArea textarea {{
            background-color: #1A1F2B !important;
            color: #F3F4F6 !important;
            border-color: #39465E !important;
        }}

        /* Captions and help text: #9CA3AF is too dim on black for the
           hints that explain what a field means. */
        [data-testid="stCaptionContainer"],
        [data-testid="stCaptionContainer"] * {{
            color: #C7CDD6 !important;
        }}

        /* Headings: Streamlit's newer DOM does not always match the
           [class*="css"] selector above, which left h4/h5/h6 rendering in
           their default near-black on the dark page. */
        h1, h2, h3, h4, h5, h6,
        .stMarkdown h1, .stMarkdown h2, .stMarkdown h3,
        .stMarkdown h4, .stMarkdown h5, .stMarkdown h6 {{
            color: #FFFFFF !important;
        }}
        .stMarkdown p, .stMarkdown li, .stMarkdown strong {{
            color: #E8EAED !important;
        }}

        /* The sidebar painted white behind the dark page, showing as a
           bright strip down the left edge. */
        [data-testid="stSidebar"],
        [data-testid="stSidebarContent"],
        section[data-testid="stSidebar"] > div {{
            background-color: #141925 !important;
        }}

        /* Tab labels */
        button[data-baseweb="tab"] {{ color: #C7CDD6 !important; }}
        button[data-baseweb="tab"][aria-selected="true"] {{
            color: #FFFFFF !important;
        }}

        /* Dataframe and data editor body text */
        [data-testid="stDataFrame"] *, [data-testid="stDataEditor"] *,
        .glideDataEditor {{
            color: #F3F4F6;
        }}

        /* 2.1rem truncated six-figure values to "447.6 tC…" in a four-column
           metric row. */
        [data-testid="stMetricValue"] {{
            font-size: 1.55rem !important;
            white-space: nowrap;
        }}
        [data-testid="stMetricLabel"] {{ font-size: 1.05rem !important; }}
        div[data-testid="stSidebar"] * {{ font-size: 1.05rem; }}

        /* Bound the sidebar's stacking context so it can never render above
           the fixed navbar (z-index: 99999), regardless of Streamlit's own
           default stacking order for the sidebar element. */
        [data-testid="stSidebar"] {{
            z-index: 100 !important;
        }}
        .stButton > button {{ font-size: 1.05rem; padding: 0.6rem 1.2rem; }}

        [data-testid="stSidebarContent"] {{
            padding-top: calc(var(--carbonlens-navbar-height, {CONTENT_TOP_OFFSET_PX}px) / 2) !important;
        }}

        .block-container,
        [data-testid="stMainBlockContainer"],
        [data-testid="stAppViewBlockContainer"],
        [data-testid="stMain"] > div,
        section.main > div {{
            max-width: 100% !important;
            padding-left: 3rem !important;
            padding-right: 3rem !important;
            padding-top: var(--carbonlens-navbar-height, {CONTENT_TOP_OFFSET_PX}px) !important;
            margin-top: 0 !important;
        }}

        [data-testid="stAppViewContainer"] .element-container:first-of-type {{
            margin-top: 0 !important;
        }}

        [data-testid="stSidebarNav"] {{ display: none; }}

        {sidebar_css}

        header[data-testid="stHeader"] {{
            font-size: 16px !important;
            height: {HEADER_HEIGHT_PX}px !important;
        }}

        [data-testid="stVerticalBlock"] {{
            gap: 0rem !important;
        }}

        [data-testid="element-container"]:has(iframe) {{
            margin: 0 !important;
            padding: 0 !important;
        }}

        .carbonlens-fixed-navbar {{
            position: fixed !important;
            top: 16px !important;
            left: 2.5rem !important;
            right: 2.5rem !important;
            width: auto !important;
            z-index: 99999 !important;
            background-color: rgba(14, 17, 23, 0.15) !important;
            backdrop-filter: blur(12px) !important;
            -webkit-backdrop-filter: blur(12px) !important;
            transition: background-color 0.3s ease, box-shadow 0.3s ease !important;
            border-radius: 18px !important;
            box-shadow: 0 4px 16px rgba(0, 0, 0, 0.15) !important;
            margin: 0 !important;
            padding: 0.7rem 2rem !important;
            min-height: {NAVBAR_HEIGHT_PX}px !important;
            box-sizing: border-box !important;
            overflow: visible !important;
            
            display: flex !important;
            flex-wrap: nowrap !important;
            align-items: center !important;
            justify-content: space-between !important;
            gap: 16px 12px !important;
        }}

        .carbonlens-fixed-navbar:hover {{
            background-color: rgba(14, 17, 23, 0.35) !important;
            box-shadow: 0 4px 16px rgba(0, 0, 0, 0.4) !important;
        }}

        .carbonlens-fixed-navbar [data-testid="column"] {{
            display: flex !important;
            flex: 0 0 auto !important;
            width: auto !important;
            align-items: center !important;
            justify-content: center !important;
            height: auto !important;
            padding: 0 4px !important;
            margin: 0 !important;
        }}

        .carbonlens-fixed-navbar [data-testid="element-container"],
        .carbonlens-fixed-navbar .stMarkdown,
        .carbonlens-fixed-navbar [data-testid="stMarkdownContainer"],
        .carbonlens-fixed-navbar [data-testid="stMarkdownContainer"] p {{
            margin: 0 !important;
            padding: 0 !important;
            display: flex !important;
            align-items: center !important;
            justify-content: center !important;
            height: 100% !important;
            line-height: 1 !important;
        }}
        
        /* ------------------------------------------------------------- */
        /* Standard Navigation Links                                     */
        /* ------------------------------------------------------------- */
        .carbonlens-fixed-navbar [data-testid="stPageLink"] {{
            width: auto !important;
            background-color: transparent !important; 
            padding: 0.45rem 0.5rem !important; 
            border-radius: 20px !important;
            border: none !important; 
            display: inline-flex !important;
            align-items: center !important;
            justify-content: center !important;
            transition: all 0.2s ease !important;
            box-shadow: none !important;
            margin: 0 !important;
        }}

        .carbonlens-fixed-navbar [data-testid="stPageLink"] a,
        .carbonlens-fixed-navbar [data-testid="stPageLink"] button {{
            background: transparent !important;
            border: none !important;
            padding: 0 !important;
            margin: 0 !important;
        }}

        .carbonlens-fixed-navbar [data-testid="stPageLink"]:hover {{
            background-color: rgba(15, 23, 42, 0.75) !important; 
            border-color: transparent !important; 
            box-shadow: none !important;
        }}

        [data-testid="stPageLink"] p,
        [data-testid="stPageLink"] span,
        [data-testid="stPageLink"] a {{
            font-family: 'Noto Serif', serif !important;
            font-size: clamp(13px, 1.1vw, 16px) !important; 
            white-space: nowrap !important;
            text-align: center !important;
            line-height: 1.25 !important;
            color: #FFFFFF !important;
            transition: color 0.2s ease !important;
        }}

        .carbonlens-fixed-navbar [data-testid="stPageLink"]:hover p,
        .carbonlens-fixed-navbar [data-testid="stPageLink"]:hover span,
        .carbonlens-fixed-navbar [data-testid="stPageLink"]:hover a {{
            color: #FFFFFF !important; 
        }}

        /* ------------------------------------------------------------- */
        /* Raw HTML Dropdown architecture for About Us / Contact         */
        /* ------------------------------------------------------------- */

        .carbonlens-navbar-dropdown {{
            position: relative !important;
            display: inline-flex !important;
            align-items: center !important;
            justify-content: center !important;
            z-index: 999999 !important; 
        }}

        .carbonlens-navbar-dropdown-trigger {{
            display: inline-flex !important;
            align-items: center !important;
            justify-content: center !important;
            font-family: 'Noto Serif', serif !important;
            font-size: clamp(14px, 1.2vw, 17px) !important;
            white-space: normal !important;
            text-align: center !important;
            line-height: 1.25 !important;
            color: #FFFFFF !important;
            text-decoration: none !important;
            padding: 0.45rem 0.8rem !important;
            border-radius: 20px !important;
            transition: all 0.2s ease !important;
            margin: 0 !important;
            position: relative !important;
            z-index: 2 !important;
        }}

        .carbonlens-navbar-dropdown:hover .carbonlens-navbar-dropdown-trigger {{
            background-color: rgba(15, 23, 42, 0.75) !important;
            color: #FFFFFF !important;
        }}

        .carbonlens-navbar-dropdown-menu {{
            position: absolute !important;
            top: calc(100% + 5px) !important;
            left: 50% !important;
            transform: translateX(-50%) translateY(10px) !important;
            background-color: rgba(15, 23, 42, 0.94) !important;
            backdrop-filter: blur(10px) !important;
            -webkit-backdrop-filter: blur(10px) !important;
            border: 1px solid rgba(255, 255, 255, 0.08) !important;
            border-radius: 20px !important;
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.5) !important;
            padding: 0.5rem 0.4rem !important;
            min-width: 140px !important;
            opacity: 0 !important;
            pointer-events: none !important;
            visibility: hidden !important;
            transition: all 0.24s cubic-bezier(0.4, 0, 0.2, 1) !important;
            z-index: 999999 !important; 
        }}

        .carbonlens-navbar-dropdown-menu::before {{
            content: '' !important;
            position: absolute !important;
            top: -15px !important;
            left: -10px !important;
            right: -10px !important;
            height: 15px !important;
            background: transparent !important;
        }}

        .carbonlens-navbar-dropdown:hover .carbonlens-navbar-dropdown-menu {{
            opacity: 1 !important;
            visibility: visible !important;
            pointer-events: auto !important; 
            transform: translateX(-50%) translateY(0px) !important;
        }}

        .carbonlens-navbar-dropdown-menu a {{
            display: block !important;
            padding: 0.6rem 1.4rem !important;
            font-family: 'Noto Serif', serif !important;
            font-size: 18px !important;
            text-align: center !important;
            white-space: nowrap !important;
            color: #FFFFFF !important;
            text-decoration: none !important;
            border-radius: 14px !important;
            transition: all 0.2s ease !important;
        }}

        .carbonlens-navbar-dropdown-menu a:hover {{
            color: #FFFFFF !important;
            background-color: #5B7F45 !important;
        }}

        /* ------------------------------------------------------------- */
        /* Language Container & Compression Left Alignment               */
        /* ------------------------------------------------------------- */
        .carbonlens-lang-container {{
            display: flex !important;
            align-items: center !important;
            justify-content: center !important;
            height: 100% !important;
            width: 100% !important;
            position: relative !important;
            z-index: 10 !important;
        }}

        @media screen and (max-width: 900px) {{
            .carbonlens-fixed-navbar {{
                top: 10px !important;
                left: 10px !important;
                right: 10px !important;
            }}
            .carbonlens-fixed-navbar [data-testid="column"] {{
                justify-content: flex-start !important;
            }}
            .carbonlens-lang-container {{
                justify-content: flex-start !important;
            }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )

# ---------------------------------------------------------------------------
# Spacer helper
# ---------------------------------------------------------------------------
def spacer(px: int = 24) -> None:
    st.markdown(f"<div style='height:{px}px'></div>", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Top navigation bar
# ---------------------------------------------------------------------------
def render_navbar(active: str = "") -> None:
    logo_b64 = _b64(LOGO_PATH)
    if logo_b64:
        logo_html = (
            '<a href="/" target="_self" style="display:inline-block; line-height:0;">'
            f'<img src="data:image/png;base64,{logo_b64}" style="height:70px; display:block; border-radius:4px;">'
            "</a>"
        )
    else:
        logo_html = (
            '<a href="/" target="_self" style="text-decoration:none; '
            'font-size:1.8rem; font-weight:800; color:#FFFFFF;">CarbonLens</a>'
        )

    st.markdown('<div id="carbonlens-navbar-marker"></div>', unsafe_allow_html=True)

    # One column per link, built from NAV_LINKS rather than a fixed three.
    columns = st.columns([1.1] + NAV_LINK_WIDTHS + [1.0, 1.0, 0.8])
    logo_col = columns[0]
    link_cols = columns[1:1 + len(NAV_LINKS)]
    about_us_col, account_col, lang_col = columns[-3:]

    with logo_col:
        st.markdown(logo_html, unsafe_allow_html=True)

    for col, (label, target) in zip(link_cols, NAV_LINKS):
        with col:
            st.page_link(target, label=label)

    # IMPORTANT: these were raw <a href> links, which do a FULL page load.
    # A full load starts a new Streamlit session, and session_state is per
    # session -- so clicking "About Us" or "Sign in" silently logged the user
    # out. st.page_link navigates within the same session and keeps them
    # signed in. Styling is worth less than not losing the login.
    with about_us_col:
        st.page_link(ABOUT_US_PAGE, label="About Us")

    with account_col:
        signed_in_as = st.session_state.get(_SESSION_NAME_KEY) or st.session_state.get(
            _SESSION_USER_KEY
        )
        st.page_link(
            ACCOUNT_PAGE,
            label=signed_in_as if signed_in_as else "Sign in",
        )

    with lang_col:
        st.markdown(
            """
            <div class="carbonlens-lang-container">
                <div id="google_translate_element"></div>
            </div>
            """,
            unsafe_allow_html=True
        )

    components.html(_NAVBAR_FIX_SCRIPT + _GTRANSLATE_SCRIPT, height=0)

# ---------------------------------------------------------------------------
# Hero banner (homepage only)
# ---------------------------------------------------------------------------
def render_hero(tags: list, headline: str, subheadline: str = "") -> None:
    bg_b64 = _b64(HERO_BG_PATH)

    if bg_b64:
        bg_style = (
            f"background-image: "
            f"linear-gradient(to bottom, rgba(14, 17, 23, 0) 50%, #0e1117 100%), "
            f"linear-gradient(to left, rgba(14, 17, 23, 0) 20%, #0e1117 100%), "
            f"url('data:image/jpeg;base64,{bg_b64}');"
        )
    else:
        bg_style = """
        background-image:
            linear-gradient(
                to bottom,
                #0e1117 0%,
                #1F4E3D 20%,
                #2F855A 80%,
                #0e1117 100%
            );
        """

    tags_html = "".join([f'<span class="hero-tag">{t}</span>' for t in tags])

    st.markdown(
        f"""
        <style>
        html, body {{
            margin: 0 !important;
            padding: 0 !important;
            overflow-x: hidden !important;
        }}

        [data-testid="stAppViewContainer"],
        [data-testid="stMain"],
        [data-testid="stMainBlockContainer"],
        [data-testid="stAppViewBlockContainer"],
        .block-container,
        section.main,
        section.main > div {{
            max-width: none !important;
            margin: 0 !important;
            padding: 0 !important;
        }}

        [data-testid="stVerticalBlock"] {{
            gap: 0 !important;
        }}

        .hero-full-bleed {{
            {bg_style}
            background-size: cover !important;
            background-position: center center !important;
            background-repeat: no-repeat !important;
            width: 100vw !important;
            min-width: 100vw !important;
            min-height: 100vh !important;
            min-height: 100svh !important;
            position: relative !important;
            left: 50% !important;
            margin-left: -50vw !important;
            margin-right: -50vw !important;
            margin-top: 0 !important;
            margin-bottom: 0 !important;
            padding: calc(var(--carbonlens-navbar-height, {CONTENT_TOP_OFFSET_PX}px) + 2rem) clamp(24px, 9vw, 180px) 4rem clamp(24px, 9vw, 180px) !important;
            display: flex !important;
            flex-direction: column !important;
            justify-content: center !important;
            box-sizing: border-box !important;
            overflow: hidden !important;
        }}

        .hero-headline {{
            font-family: 'Anta', sans-serif !important;
            color: white !important;
            font-size: 55px !important; 
            font-weight: 400 !important;
            line-height: 1.2 !important;
            max-width: 760px !important;
            margin: 0 0 1.2rem 0 !important;
            text-shadow: 0 2px 10px rgba(0, 0, 0, 1) !important;
        }}

        .hero-tags-container {{
            display: flex !important;
            flex-wrap: wrap !important;
            gap: 12px !important;
            margin-bottom: 1.4rem !important;
        }}

        .hero-tag {{
            font-family: 'Anta', sans-serif !important;
            width: fit-content !important;
            padding: 0.4rem 1.1rem !important;
            background: rgba(17, 24, 39, 0.6) !important; 
            color: white !important;
            border-radius: 16px !important; 
            font-size: 16px !important; 
            letter-spacing: 0.06em !important;
            text-transform: uppercase !important;
            backdrop-filter: blur(4px) !important;
            -webkit-backdrop-filter: blur(4px) !important;
        }}

        .hero-subheadline {{
            font-family: 'Noto Serif', serif !important;
            color: #E5E7EB !important;
            font-size: clamp(1rem, 1.8vw, 1.3rem) !important; 
            line-height: 1.6 !important;
            max-width: 640px !important;
            margin: 0 !important;
            text-shadow: 0 1px 6px rgba(0, 0, 0, 1) !important;
        }}

        .hero-cta-button {{
            font-family: 'Anta', sans-serif !important;
            display: inline-flex !important;
            align-items: center !important;
            justify-content: center !important;
            width: fit-content !important;
            padding: 0.75rem 2.2rem !important;
            margin-top: 2rem !important; 
            background: linear-gradient(135deg, #2F855A, #1F4E3D) !important;
            color: #FFFFFF !important;
            border-radius: 30px !important; 
            font-size: 20px !important;
            font-weight: 600 !important;
            text-decoration: none !important;
            transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1) !important;
            box-shadow: 0 4px 15px rgba(47, 133, 90, 0.35) !important;
            border: 1px solid rgba(255, 255, 255, 0.12) !important;
        }}

        .hero-cta-button:hover {{
            transform: translateY(-2px) !important; 
            background: linear-gradient(135deg, #38A169, #2F855A) !important; 
            box-shadow: 0 6px 22px rgba(47, 133, 90, 0.55) !important;
            color: #FFFFFF !important;
        }}

        @media screen and (max-width: 900px) {{
            .hero-full-bleed {{
                padding: calc(var(--carbonlens-navbar-height, {CONTENT_TOP_OFFSET_PX}px) + 1.5rem) 1.5rem 3rem 1.5rem !important;
            }}
        }}
        </style>

        <div class="hero-full-bleed">
            <div class="hero-headline">{headline}</div>
            <div class="hero-tags-container">
                {tags_html}
            </div>
            <p class="hero-subheadline">{subheadline}</p>
            <a href="/Emission_Calculation" target="_self" class="hero-cta-button">Launch Emission Calculator</a>
        </div>
        """,
        unsafe_allow_html=True,
    )
def render_quick_link_card(column, label_top: str, title: str, target: str) -> None:
    with column:
        st.markdown(
            f"""
            <div style="border:1px solid #E5E7EB; border-radius:6px; overflow:hidden;">
                <div style="background:#F3F4F6; padding:0.6rem 1rem; font-weight:700;
                            letter-spacing:0.03em; color:#374151; font-size:0.95rem;">
                    {label_top}
                </div>
                <div style="padding:1.4rem 1rem;">
                    <div style="font-weight:600; color:#1F2937; font-size:1.15rem;">{title}</div>
                </div>
                <div style="height:6px; background:#6B8E4E;"></div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.page_link(target, label=f"Open {title}")

# ---------------------------------------------------------------------------
# Card carousel (large image cards with title/description/CTA, plus
# prev/next arrows once there are more cards than fit on one row)
# ---------------------------------------------------------------------------

def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def _image_src(image: str) -> str:
    """
    Resolve a card image reference to something usable as a CSS
    background-image url(). Accepts either:
      - an http(s) URL, used as-is
      - a filename relative to ASSETS_DIR, base64-embedded the same way
        the logo/hero background already are elsewhere in this file
    Returns "" if a local file doesn't exist, so callers can fall back
    to a plain gradient instead of a broken image.
    """
    if isinstance(image, str) and image.startswith(("http://", "https://")):
        return image
    path = ASSETS_DIR / image
    b64 = _b64(path)
    if not b64:
        return ""
    suffix = path.suffix.lower().lstrip(".")
    mime = "jpeg" if suffix in ("jpg", "jpeg") else (suffix or "png")
    return f"data:image/{mime};base64,{b64}"


# JS template for the carousel's prev/next buttons. Rendered as a plain
# (non-f) string with a __CID__ placeholder swapped in via .replace(),
# same convention as _NAVBAR_FIX_SCRIPT above — avoids f-string brace
# escaping entirely. This has to run inside components.html's iframe and
# reach into window.parent.document, exactly like the navbar script does,
# because <script> tags inserted via st.markdown()/innerHTML never
# execute in the browser — components.html is the only place in a
# Streamlit app that can attach real event listeners to the actual page.
_CAROUSEL_SCRIPT_TEMPLATE = """
<script>
(function() {
    function attach() {
        try {
            var doc = window.parent.document;
            var track = doc.getElementById('carousel-track-__CID__');
            var prevBtn = doc.getElementById('carousel-prev-__CID__');
            var nextBtn = doc.getElementById('carousel-next-__CID__');
            if (!track || !prevBtn || !nextBtn) { return; }
            if (track.__carouselWired) { return; }
            track.__carouselWired = true;

            function step() {
                var firstCard = track.querySelector('.carousel-card');
                var gap = parseFloat(window.parent.getComputedStyle(track).columnGap) || 24;
                return firstCard ? (firstCard.offsetWidth + gap) : 300;
            }

            function updateButtons() {
                var maxScroll = track.scrollWidth - track.clientWidth;
                if (maxScroll <= 4) {
                    prevBtn.style.display = 'none';
                    nextBtn.style.display = 'none';
                    return;
                }
                prevBtn.style.display = '';
                nextBtn.style.display = '';
                prevBtn.style.opacity = track.scrollLeft <= 4 ? '0.35' : '1';
                prevBtn.style.pointerEvents = track.scrollLeft <= 4 ? 'none' : 'auto';
                nextBtn.style.opacity = track.scrollLeft >= maxScroll - 4 ? '0.35' : '1';
                nextBtn.style.pointerEvents = track.scrollLeft >= maxScroll - 4 ? 'none' : 'auto';
            }

            prevBtn.addEventListener('click', function() {
                track.scrollBy({ left: -step(), behavior: 'smooth' });
            });
            nextBtn.addEventListener('click', function() {
                track.scrollBy({ left: step(), behavior: 'smooth' });
            });
            track.addEventListener('scroll', updateButtons, { passive: true });
            window.parent.addEventListener('resize', updateButtons);

            updateButtons();
        } catch (e) {
            /* ignore */
        }
    }

    attach();
    setTimeout(attach, 50);
    setTimeout(attach, 300);
    setTimeout(attach, 1000);
})();
</script>
"""


def render_card_carousel(section_title: str, cards: list, carousel_id: str = None) -> None:
    """
    A horizontally-scrollable row of large image cards (title + description
    + "Read more" over a bottom gradient), with prev/next arrow buttons.
    Shows exactly 3 per row on wide screens; if more than 3 cards are
    passed, the extras scroll into view via the arrows instead of wrapping.

    `cards` is a list of dicts, each with:
        image       - filename under assets/, or an http(s) URL
        title       - card headline
        description - 1-2 sentence summary (visually clamped to 2 lines)
        link        - page path or URL the whole card navigates to
        link_text   - optional, defaults to "Read more"
    """
    cid = carousel_id or f"{_slugify(section_title)}-{uuid.uuid4().hex[:6]}"

    cards_html = ""
    for card in cards:
        img_src = _image_src(card.get("image", ""))
        
        # --- GRADIENT ONLY AT THE BOTTOM ---
        bg = (
            f"background-image: linear-gradient(to bottom, rgba(14,17,23,0) 0%, rgba(14,17,23,0) 0%, rgba(14,17,23,0.98) 100%), url('{img_src}');"
            if img_src
            else "background-image: linear-gradient(135deg, #1F4E3D, #0e1117);"
        )
        # -----------------------------------
        
        link_text = card.get("link_text", "Read more")
        cards_html += f"""
        <a class="carousel-card" href="{card.get('link', '#')}" target="_self" style="{bg}">
            <div class="carousel-card-body">
                <div class="carousel-card-title">{card.get('title', '')}</div>
                <div class="carousel-card-desc">{card.get('description', '')}</div>
                <div class="carousel-card-cta">{link_text} &#8599;</div>
            </div>
        </a>
        """
    st.markdown(
        f"""
        <style>
        .carousel-section-{cid} {{
            width: 100%;
            margin: 1rem 0 2.5rem 0;
        }}
        .carousel-header-{cid} {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-bottom: 1rem;
        }}
        h2.carousel-title-{cid} {{
            font-family: 'Noto Serif', serif !important;
            font-size: 2rem !important;
            color: #FFFFFF !important;
            margin: 0 !important;
        }}
        .carousel-arrows-{cid} {{
            display: flex;
            gap: 10px;
        }}
        .carousel-arrow-btn {{
            width: 42px;
            height: 42px;
            border-radius: 50%;
            border: 1px solid rgba(255,255,255,0.18);
            background-color: rgba(14, 17, 23, 0.6);
            color: #FFFFFF;
            font-size: 1.2rem;
            display: flex;
            align-items: center;
            justify-content: center;
            cursor: pointer;
            transition: background-color 0.2s ease, transform 0.15s ease;
        }}
        .carousel-arrow-btn:hover {{
            background-color: rgba(91, 127, 69, 0.85);
            transform: translateY(-1px);
        }}
        .carousel-track-{cid} {{
            display: flex;
            gap: 24px;
            overflow-x: auto;
            scroll-snap-type: x mandatory;
            scrollbar-width: none;
            -ms-overflow-style: none;
            padding-bottom: 4px;
        }}
        .carousel-track-{cid}::-webkit-scrollbar {{ display: none; }}
        .carousel-card {{
            flex: 0 0 calc((100% - 48px) / 3);
            min-width: 280px;
            aspect-ratio: 1 / 1;
            border-radius: 18px;
            background-size: cover;
            background-position: center;
            position: relative;
            overflow: hidden;
            text-decoration: none;
            scroll-snap-align: start;
            box-shadow: 0 6px 20px rgba(0,0,0,0.3);
            transition: transform 0.25s ease;
        }}
        .carousel-card:hover {{
            transform: translateY(-4px);
        }}
        .carousel-card-body {{
            position: absolute;
            left: 0; right: 0; bottom: 0;
            padding: 1.4rem 1.3rem;
        }}
        .carousel-card-title {{
            font-family: 'Anta', sans-serif;
            font-size: 1.5rem;
            color: #FFFFFF;
            margin-bottom: 0.4rem;
            line-height: 1.25;
            /* Adds a strong, dark shadow right behind the title */
            text-shadow: 0 2px 6px rgba(0, 0, 0, 0.9);
        }}
        .carousel-card-desc {{
            font-family: 'Noto Serif', serif;
            font-size: 0.75rem;
            color: #E5E7EB;
            opacity: 0.85;
            margin-bottom: 0.7rem;
            display: -webkit-box;
            -webkit-line-clamp: 2;
            -webkit-box-orient: vertical;
            overflow: hidden;
            /* Adds a slightly tighter shadow for the smaller text */
            text-shadow: 0 1px 4px rgba(0, 0, 0, 0.85);
        }}
        .carousel-card-cta {{
            font-family: 'Noto Serif', serif;
            font-weight: 600;
            font-size: 1rem;
            color: #FFFFFF;
            /* Adds a shadow to the call-to-action text */
            text-shadow: 0 1px 4px rgba(0, 0, 0, 0.9);
        }}
        @media screen and (max-width: 900px) {{
            .carousel-card {{
                flex: 0 0 85%;
            }}
        }}
        </style>

        <div class="carousel-section-{cid}">
            <div class="carousel-header-{cid}">
                <h2 class="carousel-title-{cid}">{section_title}</h2>
                <div class="carousel-arrows-{cid}">
                    <div class="carousel-arrow-btn" id="carousel-prev-{cid}">&#8249;</div>
                    <div class="carousel-arrow-btn" id="carousel-next-{cid}">&#8250;</div>
                </div>
            </div>
            <div class="carousel-track-{cid}" id="carousel-track-{cid}">
                {cards_html}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    components.html(
        _CAROUSEL_SCRIPT_TEMPLATE.replace("__CID__", cid),
        height=0,
    )

# ---------------------------------------------------------------------------
# Flip card (e.g. an interactive business card)
# ---------------------------------------------------------------------------

def _find_asset(relative_stem: str):
    """
    Given a path stem relative to ASSETS_DIR (no extension), return the
    first matching file found across common image extensions, or None.
    Lets callers say "business_card/card_front" without knowing/caring
    whether the actual file is .png, .jpg, .jpeg, or .webp.
    """
    for ext in (".png", ".jpg", ".jpeg", ".webp"):
        candidate = ASSETS_DIR / f"{relative_stem}{ext}"
        if candidate.exists():
            return candidate
    return None


def _asset_data_uri(relative_stem: str) -> str:
    path = _find_asset(relative_stem)
    if not path:
        return ""
    b64 = _b64(path)
    if not b64:
        return ""
    suffix = path.suffix.lower().lstrip(".")
    mime = "jpeg" if suffix in ("jpg", "jpeg") else suffix
    return f"data:image/{mime};base64,{b64}"


def render_flip_card(
    front_image: str = "business_card/card_front",
    back_image: str = "business_card/card_back",
    width_px: int = 420,
    hint_text: str = "Click to flip",
) -> None:
    """
    A click-to-flip business card, centered on the page. Uses a hidden
    checkbox + CSS :checked sibling selector to drive the 3D flip.
    """
    front_src = _asset_data_uri(front_image)
    back_src = _asset_data_uri(back_image)

    front_bg = (
        f"background-image: url('{front_src}');"
        if front_src
        else "background-image: linear-gradient(135deg, #1F4E3D, #0e1117);"
    )
    back_bg = (
        f"background-image: url('{back_src}');"
        if back_src
        else "background-image: linear-gradient(135deg, #0e1117, #1F4E3D);"
    )

    st.markdown(
        f"""
        <style>
        .flip-card-wrap {{
            display: flex;
            flex-direction: column;
            align-items: center;
            margin-top: 3rem;       /* Keeps the top spacing */
            margin-bottom: 0.5rem;  /* Reduces the bottom spacing */
        }}

        .flip-card-checkbox {{
            display: none;
        }}

        .flip-card-scene {{
            perspective: 1600px;
            width: {width_px}px;
            max-width: 90vw;
            aspect-ratio: 7 / 4;
            cursor: pointer;
            display: block;
        }}

        .flip-card-inner {{
            position: relative;
            width: 100%;
            height: 100%;
            transition: transform 0.7s cubic-bezier(0.4, 0.2, 0.2, 1);
            transform-style: preserve-3d;
        }}

        .flip-card-checkbox:checked ~ .flip-card-scene .flip-card-inner {{
            transform: rotateX(180deg);
        }}

        .flip-card-face {{
            position: absolute;
            inset: 0;
            backface-visibility: hidden;
            border-radius: 20px;
            background-size: cover;
            background-position: center;
            box-shadow: 0 10px 30px rgba(0, 0, 0, 0.4);
            border: 1px solid rgba(255, 255, 255, 0.08);
        }}

        .flip-card-front {{
            {front_bg}
            transform: rotateX(0deg);
        }}

        .flip-card-back {{
            {back_bg}
            transform: rotateX(180deg);
        }}

        .flip-card-hint {{
            margin-top: 1rem;
            font-family: 'Noto Serif', serif;
            color: #9CA3AF;
            font-size: 0.6rem;
            letter-spacing: 0.02em;
        }}
        </style>

        <div class="flip-card-wrap">
            <input type="checkbox" id="bizcard-flip-toggle" class="flip-card-checkbox">
            <label for="bizcard-flip-toggle" class="flip-card-scene">
                <div class="flip-card-inner">
                    <div class="flip-card-face flip-card-front"></div>
                    <div class="flip-card-face flip-card-back"></div>
                </div>
            </label>
            <div class="flip-card-hint">{hint_text}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )