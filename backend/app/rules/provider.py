from pathlib import Path

from app.rules.models import RuleSet


class RuleSetNotFound(LookupError):
    """Raised when no matching rule snapshot is bundled."""


class RuleProvider:
    def __init__(self, rules_directory: Path | None = None) -> None:
        self._rules_directory = rules_directory or Path(__file__).parent

    def get_rules(self, season: int, version: str | None = None) -> RuleSet:
        path = self._rules_directory / f"season_{season}.json"
        if not path.exists():
            raise RuleSetNotFound(f"No rule set found for season {season}")

        rules = RuleSet.model_validate_json(path.read_text(encoding="utf-8"), strict=True)
        if version is not None and rules.version != version:
            raise RuleSetNotFound(f"No rule set found for season {season}, version {version}")
        return rules

