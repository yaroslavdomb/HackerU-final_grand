from enum import StrEnum

class TaskStatus(StrEnum):
    OPENED = "opened"
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    IN_REVIEW = "in_review"
    CLOSED = "closed"
    CANCELLED = "cancelled"

class UserLevel(StrEnum):
    JUNIOR = "Junior"
    MIDDLE = "Middle"
    SENIOR = "Senior"
    TLEAD = "TeamLead"

class DBRole(StrEnum):
    USER = "User"
    ADMIN = "Admin"
    SADMIN = "Supervizer"