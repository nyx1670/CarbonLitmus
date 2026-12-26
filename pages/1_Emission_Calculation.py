"""
Carbon Litmus — Emission Calculation (monthly entry)

Enter one reporting period's actuals in four blocks:

    1. Production       how many good units of each product
    2. Materials        kg bought, kg left over
    3. Energy           metered total, production sub-meter, on-site fuel
    4. Sales            how many pieces each buyer took

SALES ARE PIECES, NOT PERCENTAGES
---------------------------------
A supervisor knows they shipped 360,000 nuts to one customer. Working out
that this is 30% of output is arithmetic the computer should do — and
arithmetic a human does in their head is arithmetic that goes wrong. The
percentage appears in the Monthly Report, derived.

WHY LEFTOVER MATTERS
--------------------
Material consumed is bought minus left over, and that always exceeds what
the recipe says — scrap, rework, setup pieces. Charging products at recipe
rates would drop that gap on the floor and understate the footprint by the
yield loss. Entering leftover is what lets the engine distribute it.

Saves accumulate: saving October leaves September alone.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from storage import MonthlyRecord, StorageError, Workspace
from ui_auth import render_sidebar_account, require_login
from ui_common import inject_global_styles, render_navbar

st.set_page_config(
    page_title="Carbon Litmus – Emission Calculation",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_global_styles(hide_sidebar=False)
render_navbar(active="Emission Calculation")

user = require_login()
render_sidebar_account()

workspace = Workspace()

FUEL_TYPES = ["Diesel", "LPG", "Natural gas"]
FUEL_UNITS = {"Diesel": "L", "LPG": "kg", "Natural gas": "m3"}
COUNTRIES = ["Japan", "Thailand", "Sweden"]

# Typical yield loss. Used only to suggest a sensible purchase range, never
# to fill a number in for the supplier.
TYPICAL_YIELD_LOSS = (0.02, 0.08)

st.title("Emission Calculation")
st.caption("Enter one month of actuals. Your registered recipes do the rest.")

products = workspace.list_products(user)
if not products:
    st.warning("Register a product first.")
    st.page_link("pages/0_Products.py", label="Go to Products")
    st.stop()

records = {code: workspace.get_product(user, code) for code in products}
ready = [code for code, r in records.items() if r.has_recipe]
if not ready:
    st.warning(
        "None of your products has a recipe yet. Add kg-per-unit and "
        "kWh-per-unit on the Products page."
    )
    st.page_link("pages/0_Products.py", label="Go to Products")
    st.stop()

missing = sorted(set(products) - set(ready))
if missing:
    st.info(f"Not shown, no recipe yet: {', '.join(missing)}")

# ---------------------------------------------------------------------------
# Period
# ---------------------------------------------------------------------------

known_periods = workspace.list_periods(user)
col_period, col_new = st.columns([2, 1])
with col_period:
    options = known_periods + ["+ New period"]
    choice = st.selectbox(
        "Reporting period", options,
        index=max(len(options) - 2, 0) if known_periods else 0,
    )
with col_new:
    period = (
        st.text_input("New period (YYYY-MM)", value="2026-11")
        if choice == "+ New period" else choice
    )

try:
    existing = workspace.get_monthly(user, period)
    st.caption(f"Editing saved data for {period}.")
except StorageError:
    existing = MonthlyRecord(
        period=period, country=records[ready[0]].location or "Japan")
    st.info(f"No data saved for {period} yet.")

materials_used = sorted({
    m for code in ready for m in records[code].recipe_materials
})

tab_prod, tab_mat, tab_energy, tab_sales = st.tabs(
    ["1 · Production", "2 · Materials", "3 · Energy", "4 · Sales"]
)

# ---------------------------------------------------------------------------
with tab_prod:
    st.caption("Good units only. Scrap consumed electricity but cannot be sold.")
    production_frame = st.data_editor(
        pd.DataFrame([
            {
                "Product": code,
                "Good units": float(existing.production.get(code, 0.0)),
                "Unit": records[code].production_unit,
            }
            for code in ready
        ]),
        use_container_width=True, hide_index=True,
        disabled=["Product", "Unit"], key=f"prod_{period}",
    )
    country = st.selectbox(
        "Location (sets the grid factor)", COUNTRIES,
        index=COUNTRIES.index(existing.country)
        if existing.country in COUNTRIES else 0,
    )

# What the recipes say this production run should consume. Used for the
# purchase hints below -- a target, not a default.
planned_production = {
    row["Product"]: float(row["Good units"] or 0)
    for row in production_frame.to_dict("records")
}
required_kg: dict[str, float] = {}
for code, units in planned_production.items():
    if units <= 0:
        continue
    for material, per_unit in records[code].recipe_materials.items():
        required_kg[material] = required_kg.get(material, 0.0) + per_unit * units

# ---------------------------------------------------------------------------
with tab_mat:
    st.caption(
        "Bought minus left over is what was actually consumed. The gap "
        "against your recipe is scrap — real, and charged to products."
    )

    if required_kg:
        low, high = TYPICAL_YIELD_LOSS
        st.markdown("**For the production you entered, you need to have used:**")
        st.dataframe(
            pd.DataFrame([
                {
                    "Material": material,
                    "Recipe needs (kg)": round(kg, 1),
                    "Typical actual use (kg)": (
                        f"{kg * (1 + low):,.0f} – {kg * (1 + high):,.0f}"
                    ),
                }
                for material, kg in sorted(required_kg.items())
            ]),
            use_container_width=True, hide_index=True,
        )
        st.caption(
            "Actual use runs above the recipe because of scrap and setup "
            "pieces — typically 2–8%. Consuming *less* than the recipe is "
            "refused, since that is only possible by drawing on stock."
        )

    if not materials_used:
        st.info("Your recipes use no materials yet.")
        material_frame = pd.DataFrame(
            columns=["Material", "Bought (kg)", "Left over (kg)"])
    else:
        material_frame = st.data_editor(
            pd.DataFrame([
                {
                    "Material": m,
                    "Bought (kg)": float(
                        (existing.material_purchases.get(m) or [0.0, 0.0])[0]),
                    "Left over (kg)": float(
                        (existing.material_purchases.get(m) or [0.0, 0.0])[1]),
                }
                for m in materials_used
            ]),
            use_container_width=True, hide_index=True,
            disabled=["Material"], key=f"mat_{period}",
        )

# ---------------------------------------------------------------------------
with tab_energy:
    c1, c2 = st.columns(2)
    with c1:
        total_kwh = st.number_input(
            "Total metered electricity (kWh)", min_value=0.0,
            value=float(existing.total_electricity_kwh), step=1000.0)
    with c2:
        production_kwh = st.number_input(
            "Of which production sub-meter (kWh)", min_value=0.0,
            value=float(existing.production_electricity_kwh), step=1000.0,
            help="The remainder is site overhead — lighting, office, HVAC. "
                 "Reported separately, never charged to a product.",
        )
    if production_kwh > total_kwh:
        st.error("The production sub-meter cannot exceed the metered total.")
    else:
        st.caption(
            f"Overhead: {total_kwh - production_kwh:,.0f} kWh "
            "(reported, not attributed to any product)"
        )

    c3, c4 = st.columns(2)
    with c3:
        fuel_type = st.selectbox(
            "On-site fuel", FUEL_TYPES,
            index=FUEL_TYPES.index(existing.fuel_type)
            if existing.fuel_type in FUEL_TYPES else 0,
            key=f"fuel_type_{period}",
        )
    with c4:
        # DELIBERATELY A STATIC LABEL. Putting the unit in the label made the
        # widget's identity change whenever the fuel type changed, which
        # forced a full re-render and left every tab's content expanded at
        # once. The unit is shown underneath instead.
        fuel_quantity = st.number_input(
            "Fuel quantity", min_value=0.0,
            value=float(existing.fuel_quantity), step=100.0,
            key=f"fuel_qty_{period}",
        )
        st.caption(f"Measured in **{FUEL_UNITS[fuel_type]}**")

    st.caption(
        "Fuel is site-level and gets allocated in proportion to production "
        "electricity — an allocation choice, disclosed in every report."
    )

# ---------------------------------------------------------------------------
with tab_sales:
    st.caption(
        "How many pieces each buyer took. A buyer needs no account to "
        "receive a report. The percentage of your output is worked out for "
        "you and appears in the Monthly Report."
    )

    legacy_rows = []
    for row in existing.sales or []:
        units = row.get("units_sold")
        if units is None and row.get("share_pct") is not None:
            # Convert a legacy percentage row using the saved production.
            made = existing.production.get(row.get("product"), 0.0)
            units = made * float(row["share_pct"]) / 100.0
        legacy_rows.append({
            "Product": row.get("product", ready[0]),
            "Buyer": row.get("buyer", ""),
            "Pieces sold": float(units or 0.0),
        })

    sales_frame = st.data_editor(
        pd.DataFrame(
            legacy_rows
            or [{"Product": ready[0], "Buyer": "", "Pieces sold": 0.0}]
        ),
        num_rows="dynamic", use_container_width=True, hide_index=True,
        column_config={
            "Product": st.column_config.SelectboxColumn(
                options=ready, required=True),
            "Buyer": st.column_config.TextColumn(required=True),
            "Pieces sold": st.column_config.NumberColumn(
                min_value=0.0, format="%.0f"),
        },
        key=f"sales_{period}",
    )

    sold_by_product: dict[str, float] = {}
    for row in sales_frame.to_dict("records"):
        product = str(row.get("Product") or "").strip()
        if product:
            sold_by_product[product] = sold_by_product.get(product, 0.0) + float(
                row.get("Pieces sold") or 0)

    if sold_by_product:
        st.markdown("**Against what you made:**")
        st.dataframe(
            pd.DataFrame([
                {
                    "Product": product,
                    "Made": planned_production.get(product, 0.0),
                    "Sold": sold,
                    "Share of output": (
                        f"{sold / planned_production[product] * 100:.1f}%"
                        if planned_production.get(product, 0) > 0 else "—"
                    ),
                    "Unsold": max(planned_production.get(product, 0.0) - sold, 0.0),
                }
                for product, sold in sorted(sold_by_product.items())
            ]),
            use_container_width=True, hide_index=True,
            column_config={
                "Made": st.column_config.NumberColumn(format="%,.0f"),
                "Sold": st.column_config.NumberColumn(format="%,.0f"),
                "Unsold": st.column_config.NumberColumn(format="%,.0f"),
            },
        )
        st.caption(
            "Selling less than you made is fine — the remainder is unsold "
            "stock and its emissions stay with you. Selling *more* than you "
            "made is refused."
        )

# ---------------------------------------------------------------------------
# Save
# ---------------------------------------------------------------------------

st.divider()

if st.button(f"Save {period}", use_container_width=True, type="primary"):
    problems = []

    production = {
        code: units for code, units in planned_production.items() if units > 0
    }
    if not production:
        problems.append("Enter production for at least one product.")

    purchases = {}
    for row in material_frame.to_dict("records"):
        bought = float(row["Bought (kg)"] or 0)
        leftover = float(row["Left over (kg)"] or 0)
        if bought <= 0:
            continue
        if leftover > bought:
            problems.append(
                f"{row['Material']}: {leftover:g} kg left over is more than "
                f"the {bought:g} kg bought.")
        purchases[row["Material"]] = [bought, leftover]

    low, high = TYPICAL_YIELD_LOSS
    needed = {m for code in production for m in records[code].recipe_materials}
    for material in sorted(needed - set(purchases)):
        target = required_kg.get(material, 0.0)
        problems.append(
            f"**{material}** has no purchase recorded. Your recipes need "
            f"{target:,.0f} kg for this production, so enter roughly "
            f"{target * (1 + low):,.0f}–{target * (1 + high):,.0f} kg bought "
            "on the Materials tab (plus whatever is left over)."
        )

    if production_kwh > total_kwh:
        problems.append("The production sub-meter cannot exceed the total.")
    if total_kwh <= 0:
        problems.append("Enter the metered electricity total.")

    sales = []
    sold_totals: dict[str, float] = {}
    for row in sales_frame.to_dict("records"):
        product = str(row.get("Product") or "").strip()
        buyer = str(row.get("Buyer") or "").strip()
        units = float(row.get("Pieces sold") or 0)
        if not product or not buyer or units <= 0:
            continue
        if product not in production:
            problems.append(f"{product} is sold but has no production.")
            continue
        sales.append({"product": product, "buyer": buyer, "units_sold": units})
        sold_totals[product] = sold_totals.get(product, 0.0) + units

    for product, sold in sold_totals.items():
        made = production.get(product, 0.0)
        if sold > made + 1e-9:
            problems.append(
                f"{product}: {sold:,.0f} pieces sold but only {made:,.0f} "
                "made. You cannot sell more than you produced."
            )

    if problems:
        for p in problems:
            st.error(p)
    else:
        workspace.save_monthly(
            user,
            MonthlyRecord(
                period=period, country=country, production=production,
                material_purchases=purchases,
                total_electricity_kwh=total_kwh,
                production_electricity_kwh=production_kwh,
                fuel_type=fuel_type, fuel_quantity=fuel_quantity,
                fuel_unit=FUEL_UNITS[fuel_type], sales=sales,
            ),
        )
        st.success(f"Saved {period}.")
        st.page_link("pages/6_Monthly_Report.py", label="See the report")

if known_periods:
    st.caption(f"Saved periods: {', '.join(known_periods)}")
