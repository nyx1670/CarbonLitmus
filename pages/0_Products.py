"""
Carbon Litmus — Products (registration)

Register a product once: what type it is, what it is made of per unit, and
how much electricity one unit takes. That recipe is then reused every
month, so a supplier types it once rather than every reporting period.

CONTROLLED LISTS, NOT FREE TEXT
-------------------------------
Product type and material both come from the read-only Carbon Emission
Data Sheet. Two reasons, and the second matters more:

  1. A material with no emission factor cannot be picked, so factor lookup
     never fails at report time.
  2. Carbon Link can only compare "Nuts from A" with "Nuts from B" if both
     suppliers chose the same word. Free text makes the marketplace useless
     within a month.

WHY THERE IS NO st.form HERE
----------------------------
There was, and it caused a real bug: inside a form, widgets do not rerun
until submit, so picking "Aluminium" in the materials list left the
kg-per-unit boxes still showing whatever the previous run had — Aluminium
and Copper both, when only Aluminium was selected.

A form cannot contain a widget whose options depend on another widget in
the same form. So these are plain widgets with a button, and the inputs
follow the selection immediately. Clearing is handled explicitly on
success, which also fixes the second half of the problem: a failed attempt
used to wipe everything the user had typed.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

from carbon_math.product import (
    ELECTRICITY_ONLY_INCLUSIONS,
    GUIDE_DEFAULT_EXCLUSIONS,
    BoundaryError,
    ProductProfile,
)
from data_import import ImportError_, load_vocabularies
from product_photos import (
    ACCEPTED_TYPES,
    MAX_UPLOAD_BYTES,
    PhotoError,
    delete_photo,
    has_custom_photo,
    photo_name,
    resolve_photo,
    save_photo,
)
from storage import ProductRecord, StorageError, Workspace
from ui_auth import render_sidebar_account, require_login
from ui_common import inject_global_styles, render_navbar

st.set_page_config(
    page_title="Carbon Litmus – Products",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_global_styles(hide_sidebar=False)
render_navbar(active="Emission Calculation")

user = require_login()
render_sidebar_account()

APP_DIR = Path(__file__).resolve().parent.parent
FACTOR_SHEET = APP_DIR / "Carbon_Emission_Data_Sheet.xlsx"

workspace = Workspace()
ACTIVE_PRODUCT_KEY = "active_product_code"

# Photos are filed under the COMPANY name, matching what Carbon Link looks
# up and what make_product_placeholders.py writes.
company = st.session_state.get("auth_display_name", user)

REVIEW_STATUSES = [
    "SELF_DECLARED",
    "EVIDENCE_ATTACHED",
    "INTERNALLY_REVIEWED",
]

# Keys cleared after a SUCCESSFUL registration, and only then.
REGISTER_KEYS = (
    "reg_type", "reg_price", "reg_status", "reg_criteria",
    "reg_location", "reg_effective", "reg_materials", "reg_kwh", "reg_listed",
    "reg_photo",
)


@st.cache_data(show_spinner=False)
def _vocab(mtime: float):
    return load_vocabularies(FACTOR_SHEET)


def _clear_register_form(materials: list[str]) -> None:
    """Wipe the register inputs. Called on success only."""
    for key in REGISTER_KEYS:
        st.session_state.pop(key, None)
    for material in materials:
        st.session_state.pop(f"reg_kg_{material}", None)


def _material_inputs(chosen: list[str], prefix: str,
                     existing: dict[str, float] | None = None) -> dict[str, float]:
    """One kg-per-unit box per selected material, laid out in a row.

    Rendered OUTSIDE any form so it tracks the multiselect on every rerun.
    """
    existing = existing or {}
    amounts: dict[str, float] = {}
    if not chosen:
        st.caption("Pick one or more materials above to enter kg per unit.")
        return amounts

    columns = st.columns(min(len(chosen), 4))
    for index, material in enumerate(chosen):
        with columns[index % len(columns)]:
            amounts[material] = st.number_input(
                f"{material} (kg/unit)",
                min_value=0.0,
                value=float(existing.get(material, 0.0)),
                step=0.001, format="%.4f",
                key=f"{prefix}_kg_{material}",
            )
    return amounts


st.title("Products")
st.caption(
    "Register what you make and what one unit consumes. The recipe is reused "
    "every month — you enter it once."
)

if not FACTOR_SHEET.exists():
    st.error(
        "Carbon_Emission_Data_Sheet.xlsx is missing. Run "
        "`python3 make_dummy_data.py` to generate it."
    )
    st.stop()

try:
    vocab = _vocab(FACTOR_SHEET.stat().st_mtime)
except ImportError_ as exc:
    st.error(str(exc))
    st.stop()

if not vocab.product_types:
    st.warning(
        "The Carbon Emission Data Sheet has no ProductTypes sheet, so there "
        "is no controlled list to pick from. Regenerate it with "
        "`python3 make_dummy_data.py`."
    )
    st.stop()

existing_codes = workspace.list_products(user)

# ---------------------------------------------------------------------------
# Existing products
# ---------------------------------------------------------------------------

if existing_codes:
    rows, without_recipe = [], []
    for code in existing_codes:
        try:
            record = workspace.get_product(user, code)
        except StorageError:
            rows.append({"Product": code, "Materials": "unreadable"})
            continue
        if not record.has_recipe:
            without_recipe.append(code)
        rows.append({
            "Product": code,
            "Type": record.product_type or "—",
            "Materials": ", ".join(
                f"{m} {v:g} kg" for m, v in record.recipe_materials.items()
            ) or "— none —",
            "kWh / unit": record.recipe_kwh_per_unit,
            "Price": record.price,
            "Status": record.review_status,
            "On Carbon Link": (
                "🟢 Listed" if record.listed_on_carbon_link else "— not listed"
            ),
        })
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    if without_recipe:
        st.warning(
            f"No recipe yet for: {', '.join(without_recipe)}. A product "
            "without kg-per-unit and kWh-per-unit cannot reach the monthly "
            "report."
        )
else:
    st.info("No products registered yet. Add your first one below.")

st.divider()

# ---------------------------------------------------------------------------
# Register a new product
# ---------------------------------------------------------------------------

st.subheader("Register a product")

unused_types = [t for t in vocab.product_types if t not in existing_codes]
if not unused_types:
    st.info("Every product type in the catalogue is already registered.")
else:
    col_a, col_b = st.columns(2)
    with col_a:
        product_type = st.selectbox(
            "Product type", unused_types, key="reg_type",
            help="From the central catalogue, so buyers can compare the same "
                 "product across suppliers.",
        )
        price = st.number_input(
            "Price per unit (THB)", min_value=0.0, step=0.5, key="reg_price")
        review_status = st.selectbox(
            "Evidence level", REVIEW_STATUSES, key="reg_status")
    with col_b:
        good_part_criteria = st.text_area(
            "What counts as a good part?",
            value="Passes final dimensional and surface inspection",
            height=96, key="reg_criteria",
        )
        location = st.selectbox(
            "Location", ["Japan", "Thailand", "Sweden"], key="reg_location")
        effective_from = st.text_input(
            "Recipe effective from", value="2026-10", key="reg_effective",
            help="Earlier periods keep whatever recipe was in force then, so "
                 "old reports stay reproducible.",
        )

    st.markdown("**Recipe — what one unit consumes**")
    chosen_materials = st.multiselect(
        "Materials", vocab.materials, key="reg_materials",
        help="Only materials with an emission factor can be chosen.",
    )
    amounts = _material_inputs(chosen_materials, "reg")

    kwh_per_unit = st.number_input(
        "Electricity (kWh per unit)", min_value=0.0, step=0.01,
        format="%.3f", key="reg_kwh")

    listed = st.checkbox(
        "List on Carbon Link", value=True, key="reg_listed",
        help="Publishes this product's per-unit intensity so buyers can "
             "compare. Volumes, buyers and your site total stay private.",
    )

    st.markdown("**Photo** (optional)")
    photo_col, preview_col = st.columns([2, 1])
    with photo_col:
        uploaded_photo = st.file_uploader(
            "Product photo", type=ACCEPTED_TYPES, key="reg_photo",
            help=(
                f"Up to {MAX_UPLOAD_BYTES // 1024 // 1024} MB. Cropped square "
                "and re-saved, which also strips camera metadata such as GPS "
                "location. Leave empty to get a placeholder you can replace "
                "later."
            ),
        )
    with preview_col:
        if uploaded_photo is not None:
            st.image(uploaded_photo, caption="Will be cropped square",
                     use_container_width=True)

    if st.button("Register product", use_container_width=True, type="primary"):
        problems = []
        if not amounts or all(v <= 0 for v in amounts.values()):
            problems.append(
                "Give at least one material a kg-per-unit above zero.")
        if kwh_per_unit <= 0:
            problems.append("Electricity per unit must be above zero.")

        profile = None
        if not problems:
            try:
                profile = ProductProfile(
                    product_code=product_type,
                    good_part_criteria=good_part_criteria.strip(),
                    included=ELECTRICITY_ONLY_INCLUSIONS,
                    excluded=GUIDE_DEFAULT_EXCLUSIONS,
                    declared_unit=f"1 {vocab.unit_for(product_type)}",
                    reporting_period=effective_from.strip() or "UNSPECIFIED",
                )
            except BoundaryError as exc:
                problems.append(str(exc))

        if product_type in existing_codes:
            problems.append(f"{product_type} is already registered.")

        if problems:
            # Nothing is cleared: whatever was typed is still on screen.
            for problem in problems:
                st.error(problem)
        else:
            workspace.save_product(
                user,
                ProductRecord(
                    profile=profile,
                    production_unit=vocab.unit_for(product_type),
                    location=location,
                    product_type=product_type,
                    recipe_materials={m: v for m, v in amounts.items() if v > 0},
                    recipe_kwh_per_unit=kwh_per_unit,
                    effective_from=effective_from.strip(),
                    price=price,
                    review_status=review_status,
                    listed_on_carbon_link=listed,
                ),
            )
            if uploaded_photo is not None:
                try:
                    save_photo(uploaded_photo.getvalue(), product_type, company)
                except PhotoError as exc:
                    # The product is saved; only the photo failed. Say so
                    # rather than implying the whole thing was lost.
                    st.warning(f"{product_type} was registered, but the photo "
                               f"was not saved: {exc}")

            st.session_state[ACTIVE_PRODUCT_KEY] = product_type
            _clear_register_form(chosen_materials)
            st.success(
                f"Registered {product_type}. Add production for it on the "
                "Emission Calculation page to see it in the report."
            )
            st.rerun()

# ---------------------------------------------------------------------------
# Edit an existing product
# ---------------------------------------------------------------------------

if existing_codes:
    st.divider()
    st.subheader("Edit a product")

    code = st.selectbox("Product", existing_codes, key="edit_product")
    record = workspace.get_product(user, code)

    col_a, col_b, col_c = st.columns(3)
    with col_a:
        edit_price = st.number_input(
            "Price per unit (THB)", min_value=0.0,
            value=float(record.price), step=0.5, key=f"edit_price_{code}")
    with col_b:
        edit_status = st.selectbox(
            "Evidence level", REVIEW_STATUSES,
            index=REVIEW_STATUSES.index(record.review_status)
            if record.review_status in REVIEW_STATUSES else 0,
            key=f"edit_status_{code}")
    with col_c:
        edit_kwh = st.number_input(
            "Electricity (kWh per unit)", min_value=0.0,
            value=float(record.recipe_kwh_per_unit), step=0.01,
            format="%.3f", key=f"edit_kwh_{code}")

    # Keyed on the product code so switching product reloads its own recipe
    # instead of keeping the previous one's selection.
    edit_materials = st.multiselect(
        "Materials", vocab.materials,
        default=[m for m in record.recipe_materials if m in vocab.materials],
        key=f"edit_materials_{code}",
    )
    edit_amounts = _material_inputs(
        edit_materials, f"edit_{code}", record.recipe_materials)

    edit_listed = st.checkbox(
        "List on Carbon Link", value=record.listed_on_carbon_link,
        key=f"edit_listed_{code}")

    st.markdown("**Photo**")
    current_col, upload_col = st.columns([1, 2])
    with current_col:
        current = resolve_photo(code, company)
        if current:
            st.image(
                str(current),
                caption=(
                    photo_name(code, company) if has_custom_photo(code, company)
                    else "placeholder — no photo uploaded yet"
                ),
                use_container_width=True,
            )
    with upload_col:
        replacement = st.file_uploader(
            "Replace photo", type=ACCEPTED_TYPES, key=f"edit_photo_{code}",
            help=f"Up to {MAX_UPLOAD_BYTES // 1024 // 1024} MB. Cropped "
                 "square and re-saved, stripping camera metadata.",
        )
        if replacement is not None and st.button(
                "Upload this photo", key=f"edit_photo_go_{code}"):
            try:
                save_photo(replacement.getvalue(), code, company)
            except PhotoError as exc:
                st.error(str(exc))
            else:
                st.success("Photo updated.")
                st.rerun()

        if has_custom_photo(code, company) and st.button(
                "Remove photo", key=f"edit_photo_del_{code}"):
            delete_photo(code, company)
            st.success("Photo removed — the placeholder will show instead.")
            st.rerun()

    if st.button("Save changes", use_container_width=True):
        kept = {m: v for m, v in edit_amounts.items() if v > 0}
        if not kept:
            st.error("Give at least one material a kg-per-unit above zero.")
        elif edit_kwh <= 0:
            st.error("Electricity per unit must be above zero.")
        else:
            record.price = edit_price
            record.review_status = edit_status
            record.recipe_kwh_per_unit = edit_kwh
            record.recipe_materials = kept
            record.listed_on_carbon_link = edit_listed
            workspace.save_product(user, record)
            st.success(f"Saved {code}.")
            st.rerun()

    with st.expander("Declared boundary"):
        st.code(record.profile.boundary_statement(), language=None)
        if not record.profile.is_full_pcf:
            st.info(
                "Partial footprint. Reports for this product say so and list "
                "what is excluded."
            )

# ---------------------------------------------------------------------------
# Delete
#
# This used to be a type-the-code-to-confirm box, which had a bug: the text
# input used one fixed key, so its value survived switching products. Pick a
# different product and the box still held the previous answer, the codes
# never matched, and nothing could be deleted. A dropdown plus a tick has no
# state to go stale.
# ---------------------------------------------------------------------------

if existing_codes:
    st.divider()
    with st.expander("Delete a product"):
        to_delete = st.selectbox(
            "Product to delete", existing_codes, key="delete_target")

        periods_with_data = []
        for saved_period in workspace.list_periods(user):
            try:
                month = workspace.get_monthly(user, saved_period)
            except StorageError:
                continue
            if to_delete in month.production:
                periods_with_data.append(saved_period)

        if periods_with_data:
            st.warning(
                f"**{to_delete}** has production recorded in "
                f"{', '.join(periods_with_data)}. Deleting the product leaves "
                "those months unreportable until you remove its production on "
                "the Emission Calculation page too."
            )

        confirmed = st.checkbox(
            f"Yes, permanently delete {to_delete} and everything entered for it",
            key="delete_confirmed",
        )
        if st.button("Delete permanently", disabled=not confirmed):
            workspace.delete_product(user, to_delete)
            st.session_state.pop("delete_confirmed", None)
            st.success(f"Deleted {to_delete}.")
            st.rerun()

# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------

if existing_codes:
    st.divider()
    with st.expander("Export"):
        st.download_button(
            "Download products and recipes (JSON)",
            data=json.dumps(
                workspace.export_products(user), indent=2, ensure_ascii=False),
            file_name=f"carbonlitmus_products_{user}.json",
            mime="application/json",
            use_container_width=True,
        )
        recipe_rows = []
        for product_code in existing_codes:
            r = workspace.get_product(user, product_code)
            for material, kg in r.recipe_materials.items():
                recipe_rows.append({
                    "product": product_code, "material": material,
                    "kg_per_unit": kg,
                    "kwh_per_unit": r.recipe_kwh_per_unit,
                    "effective_from": r.effective_from,
                })
        if recipe_rows:
            st.download_button(
                "Download recipes (CSV)",
                data=pd.DataFrame(recipe_rows).to_csv(index=False),
                file_name=f"carbonlitmus_recipes_{user}.csv",
                mime="text/csv",
                use_container_width=True,
            )
