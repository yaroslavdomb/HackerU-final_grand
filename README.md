## Important

### 1) To start BE part of the project

From the `backend/` folder:

```bash
uv sync
uv run uvicorn main:app
```

#### Windows

`.vscode/settings.json`:

```json
"python.defaultInterpreterPath": "backend/.venv/Scripts/python.exe"
```

#### Linux

`.vscode/settings.json`:

```json
"python.defaultInterpreterPath": "backend/.venv/bin/python"
```

#### macOS

`.vscode/settings.json`:

```json
"python.defaultInterpreterPath": "backend/.venv/bin/python"
```

### 2) To start BE part of the project

From the `frontend/` folder:

```bash
pnpm dev
# start can took up to 30 sec
```

### 3) Main Page

Open "http://localhost:5173/login"
