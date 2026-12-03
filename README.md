# Project Overview

## Initial Admin Account

From the beginning, there is only one user in the database:

- **Role:** `Admin`
- **Deletion:** Cannot be deleted through the API
- **Role change:** Cannot have their role changed
- **Credentials:** `Admin` / `Admin123!`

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
  - `tasks`

### NoSQL Database — MongoDB 8.14

- **Database:** `python_proj_logs`
- **Collections:**
  - `admin_actions_logs`
  - `users_actions_logs`
