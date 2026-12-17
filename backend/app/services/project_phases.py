"""Populate a template project in its caller's transaction."""
from ..models.database import PhaseData
from ..templates import get_template_subsections


def add_project_phases(db, project_id, template_id, initial_idea=None):
    for sub in get_template_subsections(template_id):
        is_idea = sub["phase"] == "idea" and sub["subsection_key"] == "idea_wizard"
        db.add(PhaseData(
            project_id=project_id,
            phase=sub["phase"],
            subsection_key=sub["subsection_key"],
            sort_order=sub["sort_order"],
            content=initial_idea if initial_idea and is_idea else {},
            ai_suggestions={},
        ))
