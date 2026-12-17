"""Import a reviewed VAPAI World handoff into the existing idea phase, offline."""
import hashlib
import json
from typing import Annotated, Literal
from urllib.parse import quote
from uuid import NAMESPACE_URL, uuid5

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from sqlalchemy.exc import IntegrityError

from ..models import database
from .project_phases import add_project_phases
from ..utils import validate_project_title


Identifier = Annotated[str, StringConstraints(min_length=1, max_length=160, pattern=r"\S")]
Text = Annotated[str, StringConstraints(min_length=1, max_length=6000, pattern=r"\S")]
Number = Annotated[int, Field(gt=0, le=9007199254740991)]
Minute = Annotated[int, Field(ge=0, le=9007199254740991)]


class Document(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class VisibleFact(Document):
    id: Identifier
    eventId: Identifier
    text: Text
    learnedAt: Minute
    revealAt: Minute


class Source(Document):
    eventId: Identifier
    reference: Text
    origin: Literal["obra", "adaptacion", "ensayo", "sin-clasificar"]


TEMPLATES = {
    "episodio": database.TemplateType.EPISODE,
    "vertical": database.TemplateType.VERTICAL_DRAMA,
    "corto": database.TemplateType.SHORT_MOVIE,
}


class WorldBrief(Document):
    schema_id: Literal["vapai-brief/v1"] = Field(alias="schema")
    key: str = Field(max_length=8192)
    worldId: Identifier
    worldVersion: Number
    scope: Literal["sandbox", "canon"]
    storyId: Identifier
    storyVersion: Number
    title: str = Field(min_length=1, max_length=150, pattern=r"\S")
    eventIds: list[Identifier] = Field(min_length=1, max_length=1000)
    pieceId: Identifier
    revision: Number
    locale: str = Field(min_length=1, max_length=35, pattern=r"\S")
    format: Literal["episodio", "vertical", "corto"]
    seconds: Number
    pov: Identifier
    visibleFacts: list[VisibleFact] = Field(min_length=1, max_length=1000)
    withhold: list[Identifier] = Field(max_length=1000)
    direction: str = Field(max_length=6000)
    sources: list[Source] = Field(min_length=1, max_length=1000)
    target: Literal["vapai-writer"]
    release: Literal["internal"]

    @model_validator(mode="after")
    def check_links(self):
        parts = (self.worldId, self.scope, self.storyId, self.pieceId,
                 self.revision, self.locale, self.target)
        expected = "/".join(quote(str(s), safe="!~*'()") for s in parts)
        if self.key != expected or self.storyVersion != self.revision:
            raise ValueError("Delivery key or revision mismatch")
        events = set(self.eventIds)
        if len(events) != len(self.eventIds) or [s.eventId for s in self.sources] != self.eventIds:
            raise ValueError("Each event needs one ordered source")
        if self.scope == "canon" and any(s.origin == "ensayo" for s in self.sources):
            raise ValueError("Rehearsal material is restricted to the sandbox")
        ids = self.withhold + [f.id for f in self.visibleFacts]
        if len(ids) != len(set(ids)):
            raise ValueError("Facts must be unique and cannot also be withheld")
        for fact in self.visibleFacts:
            if fact.eventId not in events or fact.learnedAt > fact.revealAt:
                raise ValueError("Invalid event or premature reveal")
        if len(self.model_dump_json(by_alias=True).encode()) > 200000:
            raise ValueError("World brief exceeds 200 KB")
        return self

    def idea(self):
        # Keep private IDs and administrative metadata out of the idea prompt.
        beats = [f"Minuto {f.revealAt} · {f.text}" for f in self.visibleFacts]
        return {
            "initial_idea": "\n".join([self.title, f"Punto de vista de {self.pov}", *beats, self.direction]).rstrip(),
            "runtime_target": f"{self.seconds} s",
        }


def require_studio_eligible(project):
    brief = (project.template_config or {}).get("world_brief")
    if brief and brief.get("scope") != "canon":
        raise HTTPException(
            409, "This World rehearsal is for internal review only. Import a canon revision before sending to Studio."
        )


def receive_brief(db, owner_id, brief: WorldBrief, preview=False):
    validate_project_title(brief.title)
    # The existing project PK arbitrates concurrent imports without a new table.
    project_id = uuid5(NAMESPACE_URL, f"vapai-writer/{owner_id}/{brief.key}")
    payload = brief.model_dump(by_alias=True)
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    digest = hashlib.sha256(canonical.encode()).hexdigest()
    template = TEMPLATES[brief.format]

    def existing():
        return db.query(database.Project).filter(
            database.Project.id == str(project_id),
            database.Project.owner_id == str(owner_id),
        ).first()

    def receipt(project, reused):
        if project and (project.template_config or {}).get("world_sha256") != digest:
            raise HTTPException(409, "This delivery key already has different content. Request a new revision in World.")
        return {
            "project_id": str(project.id) if project else None,
            "reused": reused, "title": project.title if project else brief.title,
            "template": template.value, "scope": brief.scope, "key": brief.key,
            "sha256": digest, "idea": brief.idea(),
        }

    previous = existing()
    if previous or preview:
        return receipt(previous, bool(previous))

    project = database.Project(
        id=project_id, owner_id=owner_id, title=brief.title,
        template=template, current_phase=database.PhaseType.IDEA,
        template_config={"world_brief": payload, "world_sha256": digest},
    )
    try:
        db.add(project)
        db.flush()
        add_project_phases(db, project_id, template.value, brief.idea())
        db.commit()
    except IntegrityError:
        db.rollback()
        previous = existing()
        if not previous:
            raise
        return receipt(previous, True)
    return receipt(project, False)
