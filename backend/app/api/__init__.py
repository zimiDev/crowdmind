"""
API routes module
"""

from flask import Blueprint

graph_bp = Blueprint('graph', __name__)
simulation_bp = Blueprint('simulation', __name__)
report_bp = Blueprint('report', __name__)

from .guards import validate_request  # noqa: E402

for _blueprint in (graph_bp, simulation_bp, report_bp):
    _blueprint.before_request(validate_request)

from . import graph  # noqa: E402, F401
from . import simulation  # noqa: E402, F401
from . import report  # noqa: E402, F401
from . import analytics  # noqa: E402, F401

