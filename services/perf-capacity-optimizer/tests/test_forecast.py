import numpy as np
from app.forecast import NodeFsForecast

def test_nodefs_linear():
    ts = [0, 3600, 7200, 10800]
    ys = [0, 10, 20, 30]
    nf = NodeFsForecast("node1", ys, ts)
    assert nf.ttf_hours is not None
