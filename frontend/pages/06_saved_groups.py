"""Saved Groups - Manage previously created targeting groups."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import json
import streamlit as st
import pandas as pd
from app.db.database import get_session
from app.db.tables import TargetingGroup, TargetingGroupResult
from app.models.targeting import (
    TargetingCriterion,
    TargetingGroupInput,
    TargetingResult,
    TargetedRegion,
    CriterionCategory,
    Operator,
    OutputResolution,
)

st.title("Gespeicherte Zielgruppen")

session = get_session()
try:
    groups = session.query(TargetingGroup).order_by(TargetingGroup.created_at.desc()).all()

    if not groups:
        st.info("Noch keine Zielgruppen gespeichert. Erstelle eine auf der **Zielgruppe bauen**-Seite.")
        st.stop()

    # Display groups as cards
    for group in groups:
        with st.expander(
            f"{group.name} -- {group.result_count or 0:,} Regionen, "
            f"{group.total_population or 0:,} Einwohner",
            expanded=False,
        ):
            col1, col2, col3 = st.columns(3)
            col1.markdown(f"**Auflösung:** {group.output_resolution}")
            col2.markdown(
                f"**Erstellt:** {group.created_at.strftime('%d.%m.%Y %H:%M') if group.created_at else '-'}"
            )
            col3.markdown(f"**ID:** {group.id}")

            # Show criteria
            if group.criteria_json:
                criteria = json.loads(group.criteria_json)
                st.markdown("**Kriterien:**")
                for c in criteria:
                    st.markdown(f"- {c.get('category', '')}: {c.get('field', '')} {c.get('operator', '')} {c.get('value', '')}")

            # Action buttons
            col1, col2, col3 = st.columns(3)

            with col1:
                if st.button("Laden", key=f"load_{group.id}", use_container_width=True):
                    # Load into session state for preview/export
                    results = session.query(TargetingGroupResult).filter_by(
                        group_id=group.id
                    ).all()

                    targeting_result = TargetingResult(
                        group_name=group.name,
                        criteria_summary=group.description or "",
                        total_regions=len(results),
                        total_population=group.total_population or 0,
                        regions=[
                            TargetedRegion(
                                region_key=r.region_key,
                                region_type=r.region_type,
                                plz=r.region_key if r.region_type == "plz" else None,
                                population=r.population,
                                data_values=json.loads(r.data_json) if r.data_json else {},
                            )
                            for r in results
                        ],
                    )
                    st.session_state.targeting_result = targeting_result
                    st.success(f"Zielgruppe '{group.name}' geladen! Gehe zur Vorschau oder Export-Seite.")

            with col2:
                if st.button("Duplizieren", key=f"dup_{group.id}", use_container_width=True):
                    new_group = TargetingGroup(
                        name=f"{group.name} (Kopie)",
                        description=group.description,
                        criteria_json=group.criteria_json,
                        output_resolution=group.output_resolution,
                        result_count=group.result_count,
                        total_population=group.total_population,
                    )
                    session.add(new_group)
                    session.flush()

                    # Copy results
                    old_results = session.query(TargetingGroupResult).filter_by(
                        group_id=group.id
                    ).all()
                    for r in old_results:
                        new_result = TargetingGroupResult(
                            group_id=new_group.id,
                            region_key=r.region_key,
                            region_type=r.region_type,
                            population=r.population,
                            data_json=r.data_json,
                        )
                        session.add(new_result)
                    session.commit()
                    st.success(f"Zielgruppe dupliziert!")
                    st.rerun()

            with col3:
                if st.button("Löschen", key=f"del_{group.id}", type="secondary", use_container_width=True):
                    session.delete(group)
                    session.commit()
                    st.success(f"Zielgruppe '{group.name}' gelöscht!")
                    st.rerun()

finally:
    session.close()
