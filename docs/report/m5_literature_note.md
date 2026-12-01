# Literature note (M5): graph drawing and graph-colouring software

**Main paper (our one source for the report)**
Fruchterman, T. M. J. and Reingold, E. M. (1991). *Graph drawing by force-directed
placement.* Software: Practice and Experience, 21(11), 1129-1164.
DOI: 10.1002/spe.4380211102. (Title, journal, volume, pages and DOI checked against the
publisher record.)

**What the paper says.** It modifies the spring-embedder model of Eades for drawing
undirected graphs with straight edges. Vertices are treated like atoms or planets:
every pair repels, and connected vertices also attract, as if joined by springs. The
layout is found by moving the vertices until the forces balance. The stated aim is
*uniform edge lengths* with a method that is simple, intuitive and efficient.

**How we use it.** To show a coloured graph the GUI needs a position for every vertex.
`src/ui/graph_view.py` calls `networkx.spring_layout`, which is an implementation of
this Fruchterman-Reingold algorithm (fixed random seed, so the picture is always the
same). Two consequences for the discussion:
* connected vertices end up close together and unconnected ones apart, so colour
  conflicts (which only happen on edges) are easy to see;
* in "Compare all three" the same layout is reused for BT, GA and MA, so the three
  colourings can be compared vertex by vertex.
For graphs with more than 500 vertices the spring layout is too slow, so the GUI falls
back to a circular layout (a design decision of ours, not from the paper).

**Tool references (supporting, used in "Development platform")**
* Hagberg, A. A., Schult, D. A. and Swart, P. J. (2008). *Exploring network structure,
  dynamics, and function using NetworkX.* Proceedings of the 7th Python in Science
  Conference (SciPy 2008), Pasadena, CA, pp. 11-15. The library that provides the layout.
* Gebremedhin, A. H., Nguyen, D., Patwary, M. M. A. and Pothen, A. (2013). *ColPack:
  Software for graph coloring and related problems in scientific computing.* ACM
  Transactions on Mathematical Software, 40(1), 1-31. An example of dedicated
  graph-colouring software (used for derivative computation in scientific computing).
  Unlike our tool it has no interactive GUI aimed at teaching; this is a point for the
  "similar applications" part.

*Check before submitting:* open each link/DOI once more and copy the citation style your
instructor wants. Do not cite anything you did not skim.
