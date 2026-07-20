from fastapi import APIRouter, HTTPException, status

from app.api.rule_schemas import RuleSetSchema, rule_set_schema
from app.rules.provider import RuleProvider, RuleSetNotFound


def build_rules_router() -> APIRouter:
    router = APIRouter(prefix="/api/rules", tags=["rules"])

    @router.get(
        "/{season}",
        response_model=RuleSetSchema,
        status_code=status.HTTP_200_OK,
    )
    def get_rules(season: int) -> RuleSetSchema:
        try:
            rules = RuleProvider().get_rules(season)
        except RuleSetNotFound as error:
            raise HTTPException(status_code=404, detail="Rules not found") from error
        return rule_set_schema(rules)

    return router
