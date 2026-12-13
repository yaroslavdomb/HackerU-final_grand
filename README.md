# Project Overview

## Initial Admin Account

From the beginning, there is only one user in the database:

- **Role:** `Admin`
- **Credentials:** `Admin` / `Admin123!`
- **Purpose:** Set the roles for any other users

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
  - `admin_actions_logs`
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
- **/api/v1/admin/test** = POST, create test users (4-12), tasks per user (5-12) and actions per user (5-18); returns usernames, the password of each user is equal to the username
