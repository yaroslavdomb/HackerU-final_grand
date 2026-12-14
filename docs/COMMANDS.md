## START PROJECT

```bash
uv run uvicorn main:app --reload
```

## UPDATE requirements.txt

```bash
uv export --format requirements-txt --no-hashes -o requirements.txt
```

## TESTING

### verbose levels

```bash
-q   = short output: dots instead of test names + summary
```

```bash
-v   = test name + result
```

```bash
-vv  = -v + comparison of values in case of error
```

```bash
-vvv = -vv + arg values are not truncated
```

### run ALL test

```bash
uv run pytest -v
```

### run ALL test inside folder routers:

```bash
uv run pytest tests/routers/test_task.py -v
```

### run single test inside folder routers:

```bash
uv run pytest tests/routers/test_task.py::test_create_task -v
```
