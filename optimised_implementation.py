"""
COS730 Assignment 2 – Task 5: Optimised Implementation
=======================================================
This module re-implements the Intelligent Submission and Review System
aligned with the redesigned (optimised) sequence diagram.

Key improvements over baseline:
  1. SRP-compliant classes – each class has one cohesive responsibility.
  2. ReviewerFilter extracted – conflict/workload logic removed from Reviewer.
  3. DecisionEngine with decision table – replaces scattered if/else logic.
  4. SubmissionController no longer a God-object – delegates to pipeline.
  5. NotificationService uses a single notify(outcome) method.
  6. Reduced total method call depth.
  7. Loose coupling via dependency injection throughout.
"""

import random
from enum import Enum, auto
from dataclasses import dataclass, field


# ---------------------------------------------------------------------------
# Value objects / enums
# ---------------------------------------------------------------------------

class Outcome(Enum):
    ACCEPTED = auto()
    REJECTED = auto()
    REVISION = auto()


@dataclass
class SubmissionData:
    title:    str
    author:   str
    content:  str
    keywords: str


@dataclass
class ReviewerRecord:
    reviewer_id: int
    name:        str
    workload:    int


@dataclass
class EvaluationResult:
    submission_id: str
    scores:        list[float]
    average:       float
    consensus:     bool
    outcome:       Outcome


# ---------------------------------------------------------------------------
# Decision Table  (Task 3 as I code)
# ---------------------------------------------------------------------------
#
# | average >= 7.0 | average < 4.0 | consensus | => Outcome   |
# |----------------|---------------|-----------|--------------|
# |      Y         |       N       |     Y     |  ACCEPTED    |
# |      Y         |       N       |     N     |  REVISION    |
# |      N         |       N       |     Y/N   |  REVISION    |
# |      N         |       Y       |     Y/N   |  REJECTED    |
# ---------------------------------------------------------------------------

class DecisionEngine:
    """
    Task 3 / Task 4 improvement.
    Centralises ALL decision logic in one place, replacing the three scattered
    self-messages (calculateAverage, checkConsensus, applyRules) on
    EvaluationManager in the baseline diagram.
    Implements the decision table as a pure, testable function.
    """

    ACCEPTANCE_THRESHOLD: float = 7.0
    REJECTION_THRESHOLD:  float = 4.0
    CONSENSUS_DEVIATION:  float = 2.5

    def decide(self, scores: list[float]) -> tuple[float, bool, Outcome]:
        """
        Applies the decision table and returns (average, consensus, outcome).
        Single public method replaces three baseline self-calls.
        """
        average   = self._calculate_average(scores)
        consensus = self._check_consensus(scores, average)
        outcome   = self._apply_table(average, consensus)
        return average, consensus, outcome

    # -- private helpers (not exposed as separate public diagram messages) --

    def _calculate_average(self, scores: list[float]) -> float:
        return sum(scores) / len(scores) if scores else 0.0

    def _check_consensus(self, scores: list[float], avg: float) -> bool:
        if len(scores) < 2:
            return True
        return all(abs(s - avg) <= self.CONSENSUS_DEVIATION for s in scores)

    def _apply_table(self, average: float, consensus: bool) -> Outcome:
        """Decision table lookup – single source of truth."""
        high    = average >= self.ACCEPTANCE_THRESHOLD
        low     = average <  self.REJECTION_THRESHOLD

        if high and consensus:
            return Outcome.ACCEPTED
        if low:
            return Outcome.REJECTED
        return Outcome.REVISION


# ---------------------------------------------------------------------------
# Validator  (unchanged responsibility, slightly cleaned)
# ---------------------------------------------------------------------------

class Validator:
    """Single responsibility: validate submission format and completeness."""

    _REQUIRED = ("title", "author", "content", "keywords")

    def validate(self, data: SubmissionData) -> bool:
        """Replaces baseline validateFormat(data) – same logic, typed input."""
        return all(getattr(data, f, None) for f in self._REQUIRED)


# ---------------------------------------------------------------------------
# ReviewerFilter  (NEW – extracted from Reviewer, fixes baseline SRP flaw)
# ---------------------------------------------------------------------------

class ReviewerFilter:
    """
    Optimisation: Responsibility for filtering reviewers moved OUT of Reviewer
    and into a dedicated, cohesive class.
    Eliminates the baseline anti-pattern of calling filterConflicts /
    checkWorkload ON a Reviewer object.
    """

    WORKLOAD_THRESHOLD: int = 5

    def filter(self, records: list[ReviewerRecord],
               author: str) -> list[ReviewerRecord]:
        """Single call replaces two baseline messages."""
        return [
            r for r in records
            if r.name != author and r.workload < self.WORKLOAD_THRESHOLD
        ]


# ---------------------------------------------------------------------------
# Database  (unchanged interface, same persistence responsibility)
# ---------------------------------------------------------------------------

class Database:
    """Single responsibility: persistence of all domain objects."""

    _submission_counter: int = 0
    _submissions: dict  = {}
    _reviewers: list[ReviewerRecord] = [
        ReviewerRecord(1, "Dr. Adams",   2),
        ReviewerRecord(2, "Dr. Baker",   5),
        ReviewerRecord(3, "Dr. Chen",    1),
        ReviewerRecord(4, "Dr. Diallo",  3),
        ReviewerRecord(5, "Dr. Evans",   6),
    ]
    _scores: dict = {}

    def save_submission(self, data: SubmissionData) -> str:
        Database._submission_counter += 1
        sid = f"SUB-{Database._submission_counter:04d}"
        Database._submissions[sid] = data
        return sid

    def get_reviewers(self) -> list[ReviewerRecord]:
        return list(Database._reviewers)

    def save_scores(self, submission_id: str,
                    scores: dict[int, float]) -> None:
        Database._scores[submission_id] = scores


# ---------------------------------------------------------------------------
# Reviewer  (simplified – no longer responsible for filtering)
# ---------------------------------------------------------------------------

class Reviewer:
    """
    Optimisation: Reviewer now has a single responsibility – performing review.
    filterConflicts and checkWorkload have been moved to ReviewerFilter.
    """

    def __init__(self, record: ReviewerRecord):
        self.reviewer_id = record.reviewer_id
        self.name        = record.name
        self.workload    = record.workload
        self._submission_id: str | None = None

    def assign(self, submission_id: str) -> None:
        self._submission_id = submission_id

    def generate_score(self) -> float:
        """Returns a review score (simulation of expert evaluation)."""
        return round(random.uniform(1.0, 10.0), 2)


# ---------------------------------------------------------------------------
# ReviewerManager  (leaner – delegates filtering to ReviewerFilter)
# ---------------------------------------------------------------------------

class ReviewerManager:
    """
    Optimisation: ReviewerManager coordinates retrieval and delegates
    filtering to ReviewerFilter. No longer misplaces logic on Reviewer.
    """

    def __init__(self, database: Database,
                 reviewer_filter: ReviewerFilter):
        self._database = database
        self._filter   = reviewer_filter

    def get_available_reviewers(self, author: str,
                                count: int = 3) -> list[Reviewer]:
        """
        Single cohesive method:
          1. fetch from DB
          2. filter (conflict + workload) via ReviewerFilter
          3. wrap in Reviewer objects
          4. return up to `count` reviewers
        """
        records  = self._database.get_reviewers()          
        filtered = self._filter.filter(records, author)     
        return [Reviewer(r) for r in filtered[:count]]


# ---------------------------------------------------------------------------
# EvaluationManager  (leaner – delegates decision to DecisionEngine)
# ---------------------------------------------------------------------------

class EvaluationManager:
    """
    Optimisation: EvaluationManager collects scores and delegates all
    decision logic to DecisionEngine.  The three baseline self-messages
    (calculateAverage, checkConsensus, applyRules) collapse into a single
    call to DecisionEngine.decide().
    """

    def __init__(self, database: Database,
                 decision_engine: DecisionEngine):
        self._database        = database
        self._decision_engine = decision_engine

    def evaluate(self, submission_id: str,
                 reviewers: list[Reviewer]) -> EvaluationResult:
        """
        Replaces startEvaluation + saveScore loop + three self-messages.
        Returns an EvaluationResult value object (no side-effect coupling
        with NotificationService).
        """
        scores     = {}
        score_list = []

        # loop [each reviewer]: collect scores
        for reviewer in reviewers:
            s = reviewer.generate_score()
            scores[reviewer.reviewer_id] = s
            score_list.append(s)

        # Persist in one call (batched – replaces per-score saveScore calls)
        self._database.save_scores(submission_id, scores)

        # Decision table evaluation (single call)
        average, consensus, outcome = self._decision_engine.decide(score_list)

        return EvaluationResult(
            submission_id=submission_id,
            scores=score_list,
            average=average,
            consensus=consensus,
            outcome=outcome,
        )


# ---------------------------------------------------------------------------
# NotificationService  (unified notify method)
# ---------------------------------------------------------------------------

class NotificationService:
    """
    Optimisation: Three separate notify* methods collapsed into one
    notify(outcome) method, eliminating branching duplication.
    """

    def __init__(self, ui: "UI"):
        self._ui = ui

    def notify(self, submission_id: str, outcome: Outcome) -> None:
        """Single entry point – replaces notifyAcceptance/Rejection/Revision."""
        self._ui.send_notification(submission_id, outcome.name)


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------

class UI:
    """Unchanged responsibility: entry point and notification display."""

    def __init__(self):
        self._last_notification: dict | None = None

    def send_notification(self, submission_id: str, outcome: str) -> None:
        self._last_notification = {
            "submission_id": submission_id,
            "outcome":       outcome,
        }

    def return_error(self, message: str) -> dict:
        return {"error": message}

    def get_last_notification(self) -> dict | None:
        return self._last_notification


# ---------------------------------------------------------------------------
# SubmissionController  (thin orchestrator – no longer a God-object)
# ---------------------------------------------------------------------------

class SubmissionController:
    """
    Optimisation: Controller is now a thin pipeline orchestrator.
    It no longer knows about Reviewer internals, EvaluationManager details,
    or notification variants.  Each collaborator has a clean interface.
    """

    def __init__(self, validator: Validator,
                 database: Database,
                 reviewer_manager: ReviewerManager,
                 evaluation_manager: EvaluationManager,
                 notification_service: NotificationService,
                 ui: UI):
        self._validator            = validator
        self._database             = database
        self._reviewer_manager     = reviewer_manager
        self._evaluation_manager   = evaluation_manager
        self._notification_service = notification_service
        self._ui                   = ui
        self.call_count            = 0

    def submit(self, data: SubmissionData) -> dict:
        """Thin orchestration – delegates all work to collaborators."""
        self.call_count = 0

        # 1. Validate
        self.call_count += 1
        if not self._validator.validate(data):
            self.call_count += 1
            return self._ui.return_error("Invalid submission format")

        # 2. Persist
        self.call_count += 1
        submission_id = self._database.save_submission(data)

        # 3. Acquire reviewers (single call – internally handles filter)
        self.call_count += 1
        reviewers = self._reviewer_manager.get_available_reviewers(data.author)

        # 4. Assign reviewers
        for reviewer in reviewers:
            self.call_count += 1
            reviewer.assign(submission_id)

        # 5. Evaluate (single call returns result with outcome)
        self.call_count += 1
        result = self._evaluation_manager.evaluate(submission_id, reviewers)

        # 6. Notify (single unified call)
        self.call_count += 1
        self._notification_service.notify(submission_id, result.outcome)

        return self._ui.get_last_notification() or {}


# ---------------------------------------------------------------------------
# System factory
# ---------------------------------------------------------------------------

def build_optimised_system() -> tuple[UI, SubmissionController]:
    """Wires all components with dependency injection."""
    ui                   = UI()
    validator            = Validator()
    database             = Database()
    reviewer_filter      = ReviewerFilter()
    decision_engine      = DecisionEngine()
    reviewer_manager     = ReviewerManager(database, reviewer_filter)
    evaluation_manager   = EvaluationManager(database, decision_engine)
    notification_service = NotificationService(ui)
    controller           = SubmissionController(
        validator, database, reviewer_manager,
        evaluation_manager, notification_service, ui
    )
    return ui, controller


def researcher_submit(controller: SubmissionController,
                      data: SubmissionData) -> dict:
    return controller.submit(data)


# ---------------------------------------------------------------------------
# Quick smoke test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    random.seed(42)

    valid_data = SubmissionData(
        title    = "Deep Learning for Code Review Automation",
        author   = "Dr. Smith",
        content  = "This paper explores transformer-based approaches...",
        keywords = "deep learning, code review, NLP",
    )
    invalid_data = SubmissionData(
        title    = "Incomplete Paper",
        author   = "",
        content  = "...",
        keywords = "test",
    )

    ui, ctrl = build_optimised_system()

    print("=== OPTIMISED SYSTEM – VALID SUBMISSION ===")
    result = researcher_submit(ctrl, valid_data)
    print(f"Result      : {result}")
    print(f"Method calls: {ctrl.call_count}")

    print("\n=== OPTIMISED SYSTEM – INVALID SUBMISSION ===")
    ui2, ctrl2 = build_optimised_system()
    result2 = researcher_submit(ctrl2, invalid_data)
    print(f"Result      : {result2}")
    print(f"Method calls: {ctrl2.call_count}")
