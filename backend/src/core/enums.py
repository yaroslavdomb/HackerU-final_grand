from enum import StrEnum


class TaskStatus(StrEnum):
    """Status of a task.

    Stored in PostgreSQL as the `taskstatus` enum. 
    Setting CLOSED requires the TASK_APPROVE permission 
    Setting CANCELLED requires TASK_CANCEL (see EXTRA_CONDITION).
    """
    OPENED = "opened"
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    IN_REVIEW = "in_review"
    CLOSED = "closed"
    CANCELLED = "cancelled"

class UserLevel(StrEnum):
    """Role of a user.

    Stored in PostgreSQL as the `userlevel` enum; 
    New users get JUNIOR.
    The role defines the set of permissions in USER_PERMISSION.
    """
    JUNIOR = "Junior"
    MIDDLE = "Middle"
    SENIOR = "Senior"
    TLEAD = "TeamLead"
    ADMIN = "Admin"

class Permissions(StrEnum):
    """Object and action user can execute with.

    Values have the form "<item>:<action>".
    """
    TASK_READ = "task:read"
    TASK_CREATE = "task:create"
    TASK_EDIT_CONTENT = "task:edit_content"
    TASK_EDIT_STATUS = "task:edit_status"
    TASK_EDIT_DEADLINE = "task:edit_deadline"
    TASK_EDIT_OWNER = "task:edit_owner"
    TASK_EDIT_SEVERITY = "task:edit_severity"
    TASK_DELETE = "task:delete"
    TASK_APPROVE = "task:approve"
    TASK_CANCEL = "task:cancel"
    TASK_IMPORT = "task:import"
    TASK_EXPORT = "task:export"
    TASK_CHANGES = "task:changes"
    ROLE_CHANGE = "role:change"
    PROFILE_VIEW = "profile:view"
    HEALTH_CHECK = "health:check"
    TEST_DATA_CREATE = "test_data:create"
    TESTS_EXECUTE = "tests:execute"

USER_PERMISSION: dict[UserLevel, set[Permissions]] = {
    UserLevel.ADMIN: {
        Permissions.ROLE_CHANGE,
        Permissions.PROFILE_VIEW,
        Permissions.HEALTH_CHECK,
        Permissions.TASK_IMPORT,
        Permissions.TASK_EXPORT,
        Permissions.TEST_DATA_CREATE,
        Permissions.TESTS_EXECUTE
    },
    UserLevel.JUNIOR: {
        Permissions.TASK_READ,
        Permissions.TASK_EDIT_CONTENT,
        Permissions.PROFILE_VIEW
    },
    UserLevel.MIDDLE: {
        Permissions.TASK_READ,
        Permissions.TASK_EDIT_CONTENT,
        Permissions.TASK_EDIT_STATUS,
        Permissions.TASK_EDIT_SEVERITY,
        Permissions.TASK_IMPORT,
        Permissions.TASK_EXPORT,
        Permissions.TASK_CHANGES,
        Permissions.PROFILE_VIEW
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
        Permissions.TASK_IMPORT,
        Permissions.TASK_EXPORT,
        Permissions.TASK_CHANGES,
        Permissions.PROFILE_VIEW
    },
    UserLevel.TLEAD: {
        Permissions.TASK_READ,
        Permissions.TASK_EDIT_CONTENT,
        Permissions.TASK_EDIT_STATUS,
        Permissions.TASK_EDIT_SEVERITY,
        Permissions.TASK_EDIT_DEADLINE,
        Permissions.TASK_EDIT_OWNER,
        Permissions.TASK_CREATE,
        Permissions.TASK_DELETE,
        Permissions.TASK_APPROVE,
        Permissions.TASK_CANCEL,
        Permissions.TASK_IMPORT,
        Permissions.TASK_EXPORT,
        Permissions.TASK_CHANGES,
        Permissions.PROFILE_VIEW,
        Permissions.HEALTH_CHECK
    }
}

EXTRA_CONDITION: dict[TaskStatus, Permissions] = {
    TaskStatus.CANCELLED: Permissions.TASK_CANCEL,
    TaskStatus.CLOSED: Permissions.TASK_APPROVE,
}