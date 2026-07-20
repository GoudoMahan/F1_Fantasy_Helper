from enum import StrEnum


class SessionStatus(StrEnum):
    CLASSIFIED = "classified"
    NOT_CLASSIFIED = "not_classified"
    DISQUALIFIED = "disqualified"
    NO_TIME = "no_time"


class QualifyingStage(StrEnum):
    NEITHER_Q2 = "neither_q2"
    ONE_Q2 = "one_q2"
    BOTH_Q2 = "both_q2"
    ONE_Q3 = "one_q3"
    BOTH_Q3 = "both_q3"
