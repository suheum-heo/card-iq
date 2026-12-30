import sys

if sys.platform == "emscripten":
    import solver as cp_model
else:
    from ortools.sat.python import cp_model
