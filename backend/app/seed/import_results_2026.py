import argparse

from app.db import SessionFactory
from app.seed.import_2026 import load_event_calendar
from app.services.official_results import OfficialResultsIngestionService
from app.services.score_breakdowns import ScoreBreakdownService
from app.sources.official_results import OfficialResultsAdapter


def import_results(through_round: int) -> tuple[int, int]:
    calendar = load_event_calendar()
    events = tuple(event for event in calendar.events if event.round_number <= through_round)
    session_count = 0
    score_count = 0
    with SessionFactory() as session:
        result_service = OfficialResultsIngestionService(session, OfficialResultsAdapter())
        scoring_service = ScoreBreakdownService(session)
        for event in events:
            summaries = result_service.refresh(event)
            session_count += len(summaries)
            score_count += scoring_service.rebuild(calendar.season, event.round_number)
            print(
                f"round {event.round_number}: sessions={len(summaries)}, "
                f"score_rows={score_count}"
            )
    return session_count, score_count


def main() -> None:
    parser = argparse.ArgumentParser(description="Import official 2026 F1 classifications")
    parser.add_argument("--through-round", type=int, default=12)
    arguments = parser.parse_args()
    sessions, scores = import_results(arguments.through_round)
    print(f"official results ready: sessions={sessions}, score_rows={scores}")


if __name__ == "__main__":
    main()
