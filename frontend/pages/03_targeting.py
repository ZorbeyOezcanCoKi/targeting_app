"""Targeting Builder - Define criteria and build targeting groups."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import streamlit as st
from app.targeting.criteria import CRITERIA_DEFINITIONS, get_all_categories
from app.models.targeting import (
    TargetingCriterion,
    TargetingGroupInput,
    CriterionCategory,
    Operator,
    OutputResolution,
)
from app.targeting.engine import execute_targeting

st.title("Zielgruppe bauen")

# Initialize session state
if "criteria_list" not in st.session_state:
    st.session_state.criteria_list = []
if "targeting_result" not in st.session_state:
    st.session_state.targeting_result = None

# Group name
group_name = st.text_input("Name der Zielgruppe", value="Neue Zielgruppe")

# Logic selector
logic = st.radio("Verknüpfung der Kriterien", ["AND", "OR"], horizontal=True,
                 format_func=lambda x: "UND (alle Kriterien müssen zutreffen)" if x == "AND"
                 else "ODER (mindestens ein Kriterium)")

# Output resolution
resolution = st.selectbox(
    "Ausgabe-Auflösung",
    [OutputResolution.PLZ, OutputResolution.KREIS, OutputResolution.GEMEINDE],
    format_func=lambda x: {"plz": "PLZ", "kreis": "Kreis", "gemeinde": "Gemeinde"}[x.value],
)

st.divider()
st.subheader("Kriterien")

# Add criterion form
categories = get_all_categories()

with st.expander("Kriterium hinzufügen", expanded=len(st.session_state.criteria_list) == 0):
    col1, col2 = st.columns(2)

    with col1:
        category = st.selectbox(
            "Kategorie",
            list(categories.keys()),
            format_func=lambda x: categories[x],
        )

    # Get fields for selected category
    cat_def = CRITERIA_DEFINITIONS.get(category, {})
    fields = cat_def.get("fields", {})

    with col2:
        field = st.selectbox(
            "Feld",
            list(fields.keys()),
            format_func=lambda x: fields[x].get("label", x) if x in fields else x,
        )

    field_def = fields.get(field, {})
    operators = field_def.get("operators", ["equals", "greater_than", "less_than"])

    OPERATOR_LABELS = {
        "equals": "ist gleich",
        "not_equals": "ist nicht gleich",
        "greater_than": "größer als",
        "less_than": "kleiner als",
        "greater_equal": "größer oder gleich",
        "less_equal": "kleiner oder gleich",
        "between": "zwischen",
        "in_list": "in Liste",
    }

    col3, col4 = st.columns(2)

    with col3:
        operator = st.selectbox(
            "Operator",
            operators,
            format_func=lambda x: OPERATOR_LABELS.get(x, x),
        )

    with col4:
        field_type = field_def.get("type", "text")
        unit = field_def.get("unit", "")

        if field_type == "percentage":
            if operator == "between":
                value = st.slider(f"Wert ({unit})", 0.0, 100.0, (10.0, 50.0), 0.5)
                value = list(value)
            else:
                value = st.number_input(f"Wert ({unit})", 0.0, 100.0, 20.0, 0.5)
        elif field_type == "number":
            if operator == "between":
                value = st.slider(f"Wert ({unit})", 0, 1_000_000, (10000, 100000), 1000)
                value = list(value)
            else:
                value = st.number_input(f"Wert ({unit})", 0, 10_000_000, 50000)
        elif field_type == "select":
            # For geographic fields, allow text input
            value = st.text_input(f"Wert", placeholder="z.B. Berlin, Hamburg")
        else:
            value = st.text_input(f"Wert")

    if st.button("Kriterium hinzufügen", type="primary"):
        criterion = TargetingCriterion(
            category=CriterionCategory(category),
            field=field,
            operator=Operator(operator),
            value=value,
        )
        st.session_state.criteria_list.append(criterion)
        st.rerun()

# Display current criteria
if st.session_state.criteria_list:
    st.markdown("### Aktuelle Kriterien:")
    for i, c in enumerate(st.session_state.criteria_list):
        cat_label = categories.get(c.category.value, c.category.value)
        field_def = CRITERIA_DEFINITIONS.get(c.category.value, {}).get("fields", {}).get(c.field, {})
        field_label = field_def.get("label", c.field)
        op_label = OPERATOR_LABELS.get(c.operator.value, c.operator.value)

        # Format value for display
        display_value = c.value
        if field_def.get("type") == "percentage" and isinstance(c.value, (int, float)):
            display_value = f"{c.value:.1f}%"
        elif isinstance(c.value, list) and field_def.get("type") == "percentage":
            display_value = f"{c.value[0]:.1f}% - {c.value[1]:.1f}%"

        col1, col2 = st.columns([5, 1])
        with col1:
            conn = " UND " if logic == "AND" else " ODER "
            prefix = f"{conn}" if i > 0 else ""
            st.markdown(f"{prefix}**{cat_label}** > {field_label} {op_label} **{display_value}**")
        with col2:
            if st.button("Entfernen", key=f"remove_{i}"):
                st.session_state.criteria_list.pop(i)
                st.rerun()

    st.divider()

    # Execute targeting
    col1, col2, col3 = st.columns(3)

    with col1:
        if st.button("Vorschau", type="primary", use_container_width=True):
            group = TargetingGroupInput(
                name=group_name,
                criteria=st.session_state.criteria_list,
                logic=logic,
                output_resolution=resolution,
            )
            with st.spinner("Berechne Zielgruppe..."):
                result = execute_targeting(group)
                st.session_state.targeting_result = result

    with col2:
        if st.button("Alle Kriterien löschen", use_container_width=True):
            st.session_state.criteria_list = []
            st.session_state.targeting_result = None
            st.rerun()

    # Show preview results
    if st.session_state.targeting_result:
        result = st.session_state.targeting_result
        st.divider()
        st.subheader("Ergebnis")

        col1, col2, col3 = st.columns(3)
        col1.metric("Regionen", f"{result.total_regions:,}")
        col2.metric("Bevölkerung", f"{result.total_population:,}")
        col3.metric("Kriterien", result.criteria_summary[:50] + "..." if len(result.criteria_summary) > 50 else result.criteria_summary)

        if result.regions:
            import pandas as pd
            df = pd.DataFrame([
                {
                    "PLZ": r.plz or r.region_key,
                    "Gemeinde": r.gemeinde_name or "",
                    "Kreis": r.kreis_name or "",
                    "Bundesland": r.land_name or "",
                    "Bevölkerung": r.population or 0,
                }
                for r in result.regions[:500]  # Limit display
            ])
            st.dataframe(df, use_container_width=True, hide_index=True)

            if result.total_regions > 500:
                st.info(f"Zeige 500 von {result.total_regions} Regionen. Exportiere für vollständige Liste.")

            st.info("Gehe zur **Export**-Seite, um die Zielgruppe herunterzuladen.")
else:
    st.info("Füge mindestens ein Kriterium hinzu, um eine Zielgruppe zu definieren.")
