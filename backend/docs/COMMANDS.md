> All backend commands are run from the `backend/` folder: `cd backend`

## START PROJECT

```bash
uv run uvicorn main:app --reload
```

## UPDATE requirements.txt

```bash
uv export --format requirements-txt --no-hashes -o requirements.txt
```

## TESTING

### args verbose levels

```bash
-q   = short output: dots instead of test names + summary
-v   = test name + result
-vv  = -v + comparison of values in case of error
-vvv = -vv + arg values are not truncated
```

### error details verbose level

```bash
--tb=auto  = regular mode, default
--tb=short = short
--tb=line  = one line per error
--tb=long  = the most detailed
--tb=no    = do not show at all
```

### run ALL test

```bash
uv run pytest -v --tb=line
```

### run ALL test with coverege

```bash
uv run pytest --cov
```

### run ALL test inside folder routers:

```bash
uv run pytest tests/routers/test_task.py -v --tb=line
```

### run single test inside folder routers:

```bash
uv run pytest tests/routers/test_task.py::test_create_task -v --tb=line
```

## RUFF

### check whole project

```bash
uv run ruff check
```

### check project with issues grouped by rules

```bash
uv run ruff check --statistics
```

### check project + apply safety fixes

```bash
uv run ruff check --fix
```

### check specific rule, one line per issue, without cache

```bash
uv run ruff check --select B008 --output-format concise --no-cache
```

### clear cache

```bash
uv run ruff clean
```

## MYPY

### check the project (config located in pyproject.toml)

```bash
uv run mypy
```
