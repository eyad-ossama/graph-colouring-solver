# Use-case diagram (owner: M5)

![Use-case diagram](usecase_diagram.png)

Files: `usecase_diagram.png`, `usecase_diagram.svg`. To redraw after a change run
`python docs/diagrams/make_usecase_diagram.py` from the repository root.

**Actors.** *User* (student or instructor) is the primary actor. *Solver engine*
(Backtracking, GA, MA) and *Validator* (`src.core.validation`) are secondary actors:
they are other parts of the system that take part in a use case.

| Use case | What the user does | Result |
|---|---|---|
| Enter graph | Types edges (one per line) and optionally vertices | Graph is read; a green/red status line shows its size or the error |
| Load example / benchmark graph | Picks a graph in the dropdown | Text appears in the boxes and the graph is drawn; known chromatic number shown |
| Load graph file | Opens a `.txt` edge list or a DIMACS `.col` file | Same as above |
| Validate input *(included)* | (automatic) | Self-loops, bad lines, unknown vertices and empty graphs are rejected with the line number |
| Show error message *(extends validate)* | (automatic) | Red message, the faulty line is highlighted |
| Select algorithm | Backtracking, GA, MA or Compare all three | Only the fields that matter are enabled |
| Set parameters, seed, time limit | Edits GA/MA fields | Values are range-checked before the run |
| Run solver(s) | Presses Run (F5) | Solvers run in a background thread; the window stays responsive |
| Check colouring with validator *(included)* | (automatic) | The verdict on screen comes from the validator, not from the solver |
| View coloured graph | Looks at the picture | Vertices coloured, conflicts red and dashed |
| View results | Opens the Coloured graph / Details tabs | Colours used, time, nodes, generations, evaluations, local-search counts |
| View convergence plot | Opens the Convergence tab | Best and average conflicts per generation (GA, MA) |
| Review run history / export CSV | Opens the Run history tab | Table of all runs; CSV for the report |
| Save image | Presses Save image | PNG / SVG / PDF of the coloured graphs |
