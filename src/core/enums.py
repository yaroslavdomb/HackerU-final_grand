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
    ADMIN = "Admin"

class Permissions(StrEnum):
    TASK_READ = "task:read"
    TASK_CREATE = "task:create"
    TASK_EDIT_CONTENT = "task:edit_content"
    TASK_EDIT_STATUS = "task:edit_status"
    TASK_EDIT_DEADLINE = "task:edit_deadline"
    TASK_EDIT_OWNER = "task:edit_owner"
    TASK_EDIT_SEVERITY = "task:edit_severity"
    TASK_DELETE = "task:delete"
    TASK_APPROVE = "task:approve"
    TASK_CANCEL = "task:cancell"
    ROLE_CHANGE = "role:change"

USER_PERMISSION: dict[UserLevel, set[Permissions]] = {
    UserLevel.ADMIN: {
            Permissions.ROLE_CHANGE,
        },
    UserLevel.JUNIOR: {
        Permissions.TASK_READ,
        Permissions.TASK_EDIT_CONTENT,
    },
    UserLevel.MIDDLE: {
        Permissions.TASK_READ,
        Permissions.TASK_EDIT_CONTENT,
        Permissions.TASK_EDIT_STATUS,
        Permissions.TASK_EDIT_SEVERITY,
    },
    UserLevel.SENIOR: {
        Permissions.TASK_READ,
        Permissions.TASK_EDIT_CONTENT,
        Permissions.TASK_EDIT_STATUS,
        Permissions.TASK_EDIT_SEVERITY,
        Permissions.TASK_EDIT_DEADLINE,
        Permissions.TASK_EDIT_OWNER,
        Permissions.TASK_CREATE,
        Permissions.TASK_APPROVE,
    },
    UserLevel.TLEAD: set(Permissions)
}

EXTRA_CONDITION: dict[TaskStatus, Permissions] = {
    TaskStatus.CANCELLED: Permissions.TASK_CANCEL,
}