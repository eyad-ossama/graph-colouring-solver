# GUI (owner: M5)

Run from the repository root:

    pip install -r requirements.txt
    python -m src.ui.app          # Linux may need: sudo apt install python3-tk

| File | Role |
|---|---|
| `app.py` | Window, wiring, background thread + queue |
| `panels.py` | Tkinter widgets: input panel, algorithm/parameter panel, result tabs |
| `graph_view.py` | matplotlib drawing (coloured graph, convergence); no Tk |
| `controller.py` | All logic without widgets: parsing, parameter checks, running, describing results |

Tests: `python -m pytest tests/test_ui.py`. The widget tests use `tests/fake_tk.py`
(no display needed); `test_real_tk_window_smoke` opens a real window when a display exists.

Rules the GUI follows: the validator's verdict is shown, not the solver's claim; all
three algorithms get the same graph, seed and time limit in Compare mode; the GUI never
modifies the Graph; default parameter values are read from `GAConfig` / `MAConfig`, so
changing a default there changes the GUI automatically.

Keys: Ctrl+Enter = draw graph, F5 = run.
