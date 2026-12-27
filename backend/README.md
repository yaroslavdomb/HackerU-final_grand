# Project Overview

## Initial Admin Account

From the beginning, there is only one user in the database:

- **Role:** `Admin`
- **Credentials:** `Admin` / `Admin123!`
- **Purpose:**
  - Set the roles for any other users
  - View/Run checkup of the application

## Roles and Permissions

There are **4** non-admin roles in the application:

- **TeamLead:** All actions
- **Senior:** All actions except cancelling and deleting tasks
- **Middle:** Read task; change task title/content; change task severity/status
- **Junior:** Read task; change task title/content

### Role Assignment Rules

- Every newly registered user gets the `Junior` role from the start.
- To promote or demote users across roles (and restrict actions accordingly), you must be logged in as `Admin`.
- Roles are defined as `ENUM`s both in the application and in the SQL database.
- When changing a user's role from the current one to a new one, provide the **exact value** shown in this documentation.

## APIs

### Auth

- **/api/v1/auth/register** = POST, new user registration

### Users

- **/api/v1/users/login** = POST
- **/api/v1/users/{user_name}/profile** = GET

### Tasks

- **/api/v1/tasks/** = POST, create new task
- **/api/v1/tasks/** = GET, all the tasks include filtering/sorting/pagination
- **/api/v1/tasks/{task_id}** = PATCH
- **/api/v1/tasks/{task_id}** = DELETE
- **/api/v1/tasks/{task_id}** = GET

### Admin

- **/api/v1/admin/health/mongo** = GET
- **/api/v1/admin/health/postgres** = GET
- **/api/v1/admin/level/{user_name}** = PATCH, change role of user
- **/api/v1/admin/gen-data** = POST, create test users (4-12), tasks per user (5-12) and actions per user (5-18); returns usernames, the password of each user is equal to the username
- **/api/v1/admin/checkup** = POST, execute self-testing of application
- **/api/v1/admin/checkup** = GET, return checkup results

## Test Data Generation

Fills both databases with random test data. Available to `Admin` only.

- **Endpoint:** `POST /api/v1/admin/gen-data`
- **Body:**
  - `users_count` (4-12)
  - `tasks_per_user` (5-12)
  - `actions_per_user` (5-18)
- **What is created:**
  - **Users** (PostgreSQL `users`): at least one of each non-admin role (`Junior`, `Middle`, `Senior`, `TeamLead`), the rest get random roles; username = `<Name>_<6 digits>`, **password = username**; created 60-90 days ago
  - **Tasks** (PostgreSQL `tasks`): `tasks_per_user` tasks owned by each user; the creator is a random user allowed to create tasks; random status, severity and deadline; dates are consistent (`created_at` <= `started_at` <= `finished_at`)
  - **Actions** (MongoDB `user_actions_logs`): `actions_per_user` records per user, in the same format as the audit log; only actions allowed to the role of the user, on the tasks the user owns
- **Response:** list of the created usernames
- If saving fails in either database, nothing is saved (500).

## Checkup

Self-testing of the application: executes the project tests with coverage and keeps the results. Available to `Admin` only.

### Execute checkup

- **Endpoint:** `POST /api/v1/admin/checkup`
- **Body:**
  - `category` - which tests to execute:
    - `Tasks` - tests `tests/**/test_task.py`, coverage of `src/**/task.py`
    - `Users` - tests `tests/**/test_user.py`, coverage of `src/**/user.py`
    - `Admin` - tests `tests/**/test_admin.py`, coverage of `src/**/admin.py`
    - `All` - all the tests, coverage of the whole `src`
  - `response_type` - `Short` | `Full`
- **Response:**
  - `Short` - summary: `id`, `category`, `executed_at`, `duration_sec`, `passed`, `failed`, `errors`, `skipped`, `coverage_percent`
  - `Full` - summary + `tests` (name and status of every test) + `coverage` (statements, missed statements, percent and missing lines per file)
- The full result is always saved to MongoDB collection `tests_actions_log`; the call itself is logged as an admin action in `admin_actions_logs`.
- **Errors:** 500 - tests could not be executed; 503 - MongoDB is not available.

### Checkup results

- **Endpoint:** `GET /api/v1/admin/checkup`
- **Query params (all optional):**
  - `from` - date (YYYY-MM-DD), inclusive; if not given - from the first record
  - `to` - date (YYYY-MM-DD), inclusive; if not given - up to the last record
  - `id` - id of a checkup; if given, `from`/`to` are ignored; 404 if not found
- **Response:** list of checkups in the `Full` form, sorted by `executed_at`

## Databases

### SQL Database — PostgreSQL 17

- **Database:** `python_final_proj`
- **Tables:**
  - `users`
    - `id`(auto, can't be changed through API)
    - `username`
    - `name`
    - `surname`
    - `lvl`
    - `phone`
    - `email`
    - `hashed_pass`
    - `created_at`(auto, can't be changed through API)
  - `tasks`
    - `id`(auto, can't be changed through API)
    - `title` (anyone)
    - `owner` (Senior+)
    - `content` (anyone)
    - `created_at` (auto, can't be changed through API)
    - `created_by` (can't be changed through API)
    - `started_at` (Senior+)
    - `finished_at` (Senior+)
    - `severity` (Moddle+)
    - `deadline` (TeamLead only!!!)
    - `status` (Moddle+)

### NoSQL Database — MongoDB 8.14

- **Database:** `python_proj_logs`
- **Collections:**
  - `admin_actions_logs` (requests to `/api/v1/admin/*`)
    - `id` (auto)
    - `method`
    - `path`
    - `query_params`
    - `input` (request body of POST/PUT/PATCH)
    - `err_details` (if exist)
    - `status_code`
    - `executed_at` (UTC)
    - `user_name` (actual | 'Unregistered')
    - `user_level` (actual | 'Unregistered')
    - `clients_metadata` (always null - filled for login/registration only)
  - `users_actions_logs`
    - `id` (auto)
    - `method`
    - `path`
    - `query_params`
    - `input` (request body, sensitive info, like 'password' field, will be masked)
    - `err_details` (if exist)
    - `status_code`
    - `executed_at` (UTC)
    - `user_name` (actual | 'Unregistered')
    - `user_level` (actual | 'Unregistered')
  - `tests_actions_log`
    - `id` (auto)
    - `category` (Tasks | Users | Admin | All)
    - `executed_at` (UTC)
    - `duration_sec`
    - `passed`
    - `failed`
    - `errors`
    - `skipped`
    - `coverage_percent`
    - `tests` (list: `name`, `status`)
    - `coverage` (list: `file`, `stmts`, `miss`, `cover`, `missing`)
