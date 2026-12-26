"""
SociMorrow Backend - Flask application factory
"""

import os
import warnings

# Suppress multiprocessing resource_tracker warnings (from third-party libraries such as transformers)
# Must be set before all other imports
warnings.filterwarnings("ignore", message=".*resource_tracker.*")

from flask import Flask, request
from .security import configure_security

from .config import Config
from .runtime import is_reloader_parent
from .utils.logger import setup_logger, get_logger


def create_app(config_class=Config):
    """Flask application factory"""
    app = Flask(__name__)
    app.config.from_object(config_class)
    
    # JSON encoding: show non-ASCII characters directly (instead of \uXXXX)
    # Flask >= 2.3 uses app.json.ensure_ascii; older versions use the JSON_AS_ASCII setting
    if hasattr(app, 'json') and hasattr(app.json, 'ensure_ascii'):
        app.json.ensure_ascii = False
    
    # Set up logging
    logger = setup_logger('socimorrow')
    
    # Print startup info only in the reloader child process (avoids printing twice in debug mode)
    is_reloader_process = os.environ.get('WERKZEUG_RUN_MAIN') == 'true'
    debug_mode = app.config.get('DEBUG', False)
    should_log_startup = not debug_mode or is_reloader_process
    
    if should_log_startup:
        logger.info("=" * 50)
        logger.info("SociMorrow Backend starting...")
        logger.info("=" * 50)
    
    # Enable CORS
    configure_security(app)
    
    # Register simulation process cleanup (ensures all simulation processes are terminated on shutdown)
    from .services.simulation_runner import SimulationRunner
    SimulationRunner.register_cleanup()
    if should_log_startup:
        logger.info("Simulation process cleanup function registered")
    
    # Close out whatever a previous backend process left "in progress"
    if not is_reloader_parent():
        from .services.reconcile import reconcile_on_startup
        reconcile_on_startup()
    
    # Request logging middleware
    @app.before_request
    def log_request():
        logger = get_logger('socimorrow.request')
        logger.debug(f"Request: {request.method} {request.path}")
    
    @app.after_request
    def log_response(response):
        logger = get_logger('socimorrow.request')
        logger.debug(f"Response: {response.status_code}")
        return response
    
    # Register blueprints
    from .api import graph_bp, simulation_bp, report_bp
    app.register_blueprint(graph_bp, url_prefix='/api/graph')
    app.register_blueprint(simulation_bp, url_prefix='/api/simulation')
    app.register_blueprint(report_bp, url_prefix='/api/report')
    
    # Health check
    @app.route('/health')
    def health():
        return {'status': 'ok', 'service': 'SociMorrow Backend'}
    
    if should_log_startup:
        logger.info("SociMorrow Backend started")
    
    return app

