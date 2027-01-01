"""The list worked out again with answers, by a run of the same code and never by hand
(design: architecture/design/questions.md). What other code may ask of it; each file here has one job."""
from bim.joblist.answers.names import own_ids
from bim.joblist.answers.said import NO_LINE
from bim.joblist.answers.state import ASK, Question, Seen, Spot, Work
from bim.joblist.answers.steps import (
    BANDS,
    Answer,
    Step,
    Stop,
    in_words,
    play,
    replay,
    stop,
)
from bim.joblist.answers.walls import NEEDLESS
from bim.joblist.answers.work import work

__all__ = [
    "ASK",
    "Answer",
    "BANDS",
    "NEEDLESS",
    "NO_LINE",
    "Question",
    "Seen",
    "Spot",
    "Step",
    "Stop",
    "Work",
    "in_words",
    "own_ids",
    "play",
    "replay",
    "stop",
    "work",
]
