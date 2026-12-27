## Important

### To start BE part of the project

From the `backend/` folder:

```bash
uv sync
uv run uvicorn main:app --reload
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
