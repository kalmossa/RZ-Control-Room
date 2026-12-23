"""Ce que les agents ont le droit de rendre. Tout le reste est refusé et renvoyé à l'agent."""

from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator

Result = Literal["fighter1", "fighter2", "draw", "no_contest", "undetermined"]
Place = Literal["card", "sheet1", "sheet2"]
Confidence = Annotated[float, Field(ge=0, le=1, description="Probabilité que ce résultat soit le bon, entre 0 et 1")]


class Evidence(BaseModel):
    tool: str = Field(description="Nom exact de l'outil appelé qui montre ce fait")
    fact: str = Field(min_length=5, max_length=400, description="Le fait observé, avec ses valeurs")


class Claim(BaseModel):
    """La conclusion de l'enquêteur."""

    true_result: Result = Field(description="Le vrai résultat du combat, ou undetermined si les preuves manquent")
    wrong_places: list[Place] = Field(description="Où la base se trompe. Liste vide si rien n'est à corriger")
    confidence: Confidence
    evidence: list[Evidence] = Field(min_length=1, max_length=6)
    summary: str = Field(min_length=10, max_length=600, description="L'explication en français, 2 phrases au plus")

    @model_validator(mode="after")
    def _undetermined_corrects_nothing(self) -> "Claim":
        if self.true_result == "undetermined" and self.wrong_places:
            raise ValueError("undetermined : wrong_places doit être vide")
        return self


class Challenge(BaseModel):
    """La réponse du contradicteur."""

    verdict: Literal["upheld", "refuted"] = Field(description="upheld : la conclusion tient. refuted : elle est fausse")
    better_result: Result = Field(description="Ton propre résultat. Identique à la conclusion si elle tient")
    weakest_point: str = Field(min_length=5, max_length=400, description="Le point le plus fragile de la conclusion")
    confidence: Confidence
    evidence: list[Evidence] = Field(min_length=1, max_length=6)


class Step(BaseModel):
    """Le compte d'un passage d'agent."""

    tool_calls: list[dict] = []
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0
    latency_ms: int = 0
    trace_id: str | None = None
