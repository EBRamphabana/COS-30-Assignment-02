"""
COS730 Assignment 2 – Task 1: Baseline Implementation
======================================================

Sequence diagram elements map to methods as follows:
  Researcher            -> researcher_submit()
  UI                   -> UI class
  SubmissionController -> SubmissionController class
  Validator            -> Validator class
  Database             -> Database class
  ReviewerManager      -> ReviewerManager class
  Reviewer             -> Reviewer class
  EvaluationManager    -> EvaluationManager class
  NotificationService  -> NotificationService class
"""

import time
import random


# ---------------------------------------------------------------------------
# Domain objects
# ---------------------------------------------------------------------------

class Submission:
    """Represents a research artefact submission."""

    def __init__(self, data: dict):
        self.data = data
        self.submission_id = None
        self.assigned_reviewers: list["Reviewer"] = []
        self.scores: list[float] = []
        self.outcome: str | None = None


class ReviewerRecord:
    """Lightweight data object stored in the Database."""

    def __init__(self, reviewer_id: int, name: str, workload: int):
        self.reviewer_id = reviewer_id
        self.name = name
        self.workload = workload


# ---------------------------------------------------------------------------
# Validator
# ---------------------------------------------------------------------------

class Validator:
    """
    Diagram element: Validator
    Responsibility (baseline): Validates the format of submitted data.
    Note:Validator only checks format.
    """

    def validateFormat(self, data: dict) -> bool:        
        """
        Diagram message: validateFormat(data)
        Returns True if valid, False if invalid.
        """
        required_fields = ["title", "author", "content", "keywords"]
        for field in required_fields:
            if field not in data or not data[field]:
                return False
        return True


# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------

class Database:
    """
    Diagram element: Database
    Responsibility (baseline): Persistence of submissions, reviewers, scores.
    Note: All persistence lives here – no separation of concerns.
    """

    _submission_counter = 0
    _submissions: dict = {}
    _reviewers: list[ReviewerRecord] = [
        ReviewerRecord(1, "Dr. Adams",   2),
        ReviewerRecord(2, "Dr. Baker",   5),
        ReviewerRecord(3, "Dr. Chen",    1),
        ReviewerRecord(4, "Dr. Diallo",  3),
        ReviewerRecord(5, "Dr. Evans",   6),
    ]
    _scores: dict = {}

    def saveSubmission(self, data: dict) -> str:        
        """
        Diagram message: saveSubmission(data)
        Returns a confirmation string (submission ID).
        """
        Database._submission_counter += 1
        sid = f"SUB-{Database._submission_counter:04d}"
        Database._submissions[sid] = data
        return sid                                          

    def fetchReviewers(self) -> list[ReviewerRecord]:     
        """
        Diagram message: fetchReviewers()
        Returns full reviewer list – no filtering applied here (baseline).
        """
        return list(Database._reviewers)

    def saveScore(self, submission_id: str, reviewer_id: int, 
                  score: float) -> None:
        """
        Diagram message: saveScore(score)
        """
        if submission_id not in Database._scores:
            Database._scores[submission_id] = {}
        Database._scores[submission_id][reviewer_id] = score


# ---------------------------------------------------------------------------
# Reviewer
# ---------------------------------------------------------------------------

class Reviewer:
    """
    Diagram element: Reviewer
    Responsibility (baseline):
      - Participates in filterConflicts and checkWorkload (called ON the
        Reviewer by ReviewerManager – tight coupling, baseline preserves this)
      - Submits scores to EvaluationManager
    """

    WORKLOAD_THRESHOLD = 5

    def __init__(self, record: ReviewerRecord):
        self.reviewer_id = record.reviewer_id
        self.name = record.name
        self.workload = record.workload
        self._assigned_submission_id: str | None = None

    # ------------------------------------------------------------------
    # Messages received from ReviewerManager (baseline: called on each
    # Reviewer object individually – tight coupling)
    # ------------------------------------------------------------------

    def filterConflicts(self, reviewer_list: list["Reviewer"],  
                        submission_author: str) -> list["Reviewer"]:
        """
        Diagram message: filterConflicts(reviewerList)
        Baseline flaw: this logic belongs in ReviewerManager, not Reviewer.
        Each Reviewer object is asked to filter the whole list.
        """
        return [r for r in reviewer_list if r.name != submission_author]

    def checkWorkload(self,                                   
                      reviewer_list: list["Reviewer"]) -> list["Reviewer"]:
        """
        Diagram message: checkWorkload(reviewerList)
        Baseline flaw: same as filterConflicts – wrong locus of responsibility.
        """
        return [r for r in reviewer_list
                if r.workload < self.WORKLOAD_THRESHOLD]

    def submitScore(self, evaluation_manager: "EvaluationManager",  
                    submission_id: str) -> float:
        """
        Diagram message: submitScore(score)
        Reviewer generates and submits a score to EvaluationManager.
        """
        score = round(random.uniform(1.0, 10.0), 2)
        evaluation_manager.saveScore(score, submission_id, self.reviewer_id)
        return score

    def assignReview(self, submission_id: str) -> None:    
        """
        Diagram message: assignReview()
        Baseline flaw: SubmissionController calls this directly on Reviewer,
        creating unnecessary direct coupling.
        """
        self._assigned_submission_id = submission_id


# ---------------------------------------------------------------------------
# ReviewerManager
# ---------------------------------------------------------------------------

class ReviewerManager:
    """
    Diagram element: ReviewerManager
    Responsibility (baseline): Coordinating reviewer retrieval and filtering.
    Note: Baseline flaw – delegates filtering work back to a Reviewer instance
          (calling filterConflicts and checkWorkload ON a Reviewer object),
          which misplaces responsibility.
    """

    def __init__(self, database: Database):
        self._database = database

    def getAvailableReviewers(self, submission_author: str) -> list[Reviewer]:
        """
        Diagram messages:
          fetchReviewers() -> reviewerList
          filterConflicts(reviewerList)
          checkWorkload(reviewerList)
          -> filteredReviewers

        Baseline flaw: creates a temporary Reviewer object just to call
        filtering methods on it (wrong responsibility allocation).
        """
        # fetchReviewers() -> reviewerList
        raw_records: list[ReviewerRecord] = self._database.fetchReviewers()
        reviewer_objects = [Reviewer(r) for r in raw_records]

        # Baseline flaw: create a proxy Reviewer to perform filtering
        proxy = reviewer_objects[0] if reviewer_objects else None
        if proxy is None:
            return []

        # filterConflicts(reviewerList) – called on Reviewer object (baseline)
        conflict_filtered = proxy.filterConflicts(reviewer_objects,
                                                  submission_author)

        # checkWorkload(reviewerList) – called on Reviewer object (baseline)
        workload_filtered = proxy.checkWorkload(conflict_filtered)

        return workload_filtered   


# ---------------------------------------------------------------------------
# EvaluationManager
# ---------------------------------------------------------------------------

class EvaluationManager:
    """
    Diagram element: EvaluationManager
    Responsibility (baseline): Score collection, aggregation, decision.
    Note: Baseline preserves separate self-calls for calculateAverage(),
          checkConsensus(), applyRules() (shown as self-messages in diagram).
    """

    ACCEPTANCE_THRESHOLD = 7.0
    REJECTION_THRESHOLD  = 4.0

    def __init__(self, database: Database,
                 notification_service: "NotificationService"):
        self._database = database
        self._notification_service = notification_service
        self._scores: list[float] = []
        self._submission_id: str | None = None

    def startEvaluation(self, submission_id: str,        
                        reviewers: list[Reviewer]) -> None:
        """
        Diagram message: startEvaluation()
        Initiates the evaluation loop – each reviewer submits a score.
        """
        self._submission_id = submission_id
        self._scores = []

        # loop [each reviewer]: reviewer.submitScore(score)
        for reviewer in reviewers:
            reviewer.submitScore(self, submission_id)

        # Self-messages (shown in diagram as internal calls)
        average = self.calculateAverage()
        consensus = self.checkConsensus()
        self.applyRules(average, consensus)

    def saveScore(self, score: float,                      
                  submission_id: str, reviewer_id: int) -> None:
        """
        Diagram message: saveScore(score)
        Receives score from Reviewer, persists to Database.
        """
        self._scores.append(score)
        self._database.saveScore(submission_id, reviewer_id, score)

    def calculateAverage(self) -> float:                 
        """
        Diagram self-message: calculateAverage()
        """
        if not self._scores:
            return 0.0
        return sum(self._scores) / len(self._scores)

    def checkConsensus(self) -> bool:               
        """
        Diagram self-message: checkConsensus()
        Returns True if score variance is within acceptable range.
        Baseline flaw: hard-coded threshold here AND in applyRules creates
        scattered decision logic.
        """
        if len(self._scores) < 2:
            return True
        avg = self.calculateAverage()
        # Consensus: no score deviates by more than 2.5 points from average
        return all(abs(s - avg) <= 2.5 for s in self._scores)

    def applyRules(self, average: float, consensus: bool) -> None: 
        """
        Diagram self-message: applyRules()
        Applies decision logic and calls NotificationService.
        Baseline flaw: decision conditions scattered (not in a decision table).
        """
        if average >= self.ACCEPTANCE_THRESHOLD and consensus:
            outcome = "accepted"
            self._notification_service.notifyAcceptance(self._submission_id)
        elif average < self.REJECTION_THRESHOLD:
            outcome = "rejected"
            self._notification_service.notifyRejection(self._submission_id)
        else:
            outcome = "revision"
            self._notification_service.notifyRevision(self._submission_id)
        return outcome


# ---------------------------------------------------------------------------
# NotificationService
# ---------------------------------------------------------------------------

class NotificationService:
    """
    Diagram element: NotificationService
    Responsibility (baseline): Dispatches outcome notifications.
    Note: Baseline preserves three separate methods, one per outcome.
    """

    def __init__(self, ui: "UI"):
        self._ui = ui

    def notifyAcceptance(self, submission_id: str) -> None: 
        """Diagram message: notifyAcceptance()"""
        self._ui.sendNotification(submission_id, "ACCEPTED")

    def notifyRejection(self, submission_id: str) -> None:   
        """Diagram message: notifyRejection()"""
        self._ui.sendNotification(submission_id, "REJECTED")

    def notifyRevision(self, submission_id: str) -> None:    
        """Diagram message: notifyRevision()"""
        self._ui.sendNotification(submission_id, "REQUIRES_REVISION")


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------

class UI:
    """
    Diagram element: UI
    Responsibility (baseline): Entry point and notification display.
    """

    def __init__(self):
        self._last_notification: dict | None = None

    def sendNotification(self, submission_id: str,   
                         outcome: str) -> None:
        """Diagram message: sendNotification()"""
        self._last_notification = {
            "submission_id": submission_id,
            "outcome": outcome,
        }

    def returnError(self, message: str) -> dict:         
        """Diagram message: return error"""
        return {"error": message}

    def getLastNotification(self) -> dict | None:
        return self._last_notification


# ---------------------------------------------------------------------------
# SubmissionController
# ---------------------------------------------------------------------------

class SubmissionController:
    """
    Diagram element: SubmissionController
    Responsibility (baseline): Orchestrates ALL interactions.
    Note: Baseline flaw  God-object / controller anti-pattern.
          SubmissionController is aware of every other component and
          coordinates all cross-component messaging.
    """

    def __init__(self, validator: Validator, database: Database,
                 reviewer_manager: ReviewerManager,
                 evaluation_manager: EvaluationManager,
                 ui: UI):
        self._validator = validator
        self._database = database
        self._reviewer_manager = reviewer_manager
        self._evaluation_manager = evaluation_manager
        self._ui = ui
        self.call_count = 0          

    def submit(self, data: dict) -> dict:
        """
        Diagram message: submit(data)
        Orchestrates the full submission workflow.
        """
        self.call_count = 0
        author = data.get("author", "")

        # ------- VALIDATION -------
        self.call_count += 1
        is_valid = self._validator.validateFormat(data)     

        if not is_valid:
            self.call_count += 1
            return self._ui.returnError("Invalid submission format")  

        # ------- PERSISTENCE -------
        self.call_count += 1
        confirmation = self._database.saveSubmission(data)  
        submission_id = confirmation

        # ------- REVIEWER ACQUISITION -------
        self.call_count += 1
        filtered_reviewers = self._reviewer_manager.getAvailableReviewers(author)
   

        # ------- REVIEWER ASSIGNMENT (loop: assign reviewers) -------
        assigned = []
        for reviewer in filtered_reviewers[:3]:             
            self.call_count += 1
            reviewer.assignReview(submission_id)            
            assigned.append(reviewer)

        # ------- EVALUATION -------
        self.call_count += 1
        self._evaluation_manager.startEvaluation(           
            submission_id, assigned)

        notification = self._ui.getLastNotification()
        return notification if notification else {}


# ---------------------------------------------------------------------------
# System factory / runner
# ---------------------------------------------------------------------------

def build_baseline_system() -> tuple[UI, SubmissionController]:
    """Wires all components together (baseline coupling – controller knows all)."""
    ui = UI()
    validator = Validator()
    database = Database()
    notification_service = NotificationService(ui)
    evaluation_manager = EvaluationManager(database, notification_service)
    reviewer_manager = ReviewerManager(database)
    controller = SubmissionController(
        validator, database, reviewer_manager, evaluation_manager, ui
    )
    return ui, controller


def researcher_submit(controller: SubmissionController,
                      data: dict) -> dict:
    """
    Diagram initiating message: submitResearchOutput(data)
    Researcher -> UI -> SubmissionController.submit(data)
    """
    return controller.submit(data)


# ---------------------------------------------------------------------------
# Quick smoke test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    random.seed(42)

    VALID_SUBMISSION = {
        "title":    "Deep Learning for Code Review Automation",
        "author":   "Dr. Smith",
        "content":  "This paper explores transformer-based approaches...",
        "keywords": "deep learning, code review, NLP",
    }

    INVALID_SUBMISSION = {
        "title":  "Incomplete Paper",
        "author": "",           
        "content": "...",
        "keywords": "test",
    }

    ui, ctrl = build_baseline_system()

    print("=== BASELINE SYSTEM – VALID SUBMISSION ===")
    result = researcher_submit(ctrl, VALID_SUBMISSION)
    print(f"Result      : {result}")
    print(f"Method calls: {ctrl.call_count}")

    print("\n=== BASELINE SYSTEM – INVALID SUBMISSION ===")
    ui2, ctrl2 = build_baseline_system()
    result2 = researcher_submit(ctrl2, INVALID_SUBMISSION)
    print(f"Result      : {result2}")
    print(f"Method calls: {ctrl2.call_count}")
