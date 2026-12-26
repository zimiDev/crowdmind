"""\nConfiguration management\nLoads configuration from the .env file in the project root\n"""

import os
import secrets
from dotenv import load_dotenv

from .runtime import env_flag

# Load the .env file from the project root
# Path: SociMorrow/.env (relative to backend/app/config.py)
project_root_env = os.path.join(os.path.dirname(__file__), '../../.env')

if os.path.exists(project_root_env):
    load_dotenv(project_root_env, override=False)
else:
    # If there is no .env in the root, try loading environment variables (for production)
    load_dotenv(override=False)


class Config:
    """Flask configuration class"""
    
    # Flask settings
    SECRET_KEY = os.environ.get('SECRET_KEY', secrets.token_hex(32))
    DEBUG = env_flag('FLASK_DEBUG')
    
    # Optional single-operator HTTP Basic authentication. Never expose an unauthenticated instance.
    ACCESS_USERNAME = os.environ.get('SOCIMORROW_USERNAME', '')
    ACCESS_PASSWORD = os.environ.get('SOCIMORROW_PASSWORD', '')
    _FRONTEND_PORT = os.environ.get('FRONTEND_PORT', '3000')
    ALLOWED_ORIGINS = tuple(x.strip().rstrip('/') for x in os.environ.get(
        'SOCIMORROW_ALLOWED_ORIGINS',
        f'http://localhost:{_FRONTEND_PORT},http://127.0.0.1:{_FRONTEND_PORT}'
    ).split(',') if x.strip())

    # JSON settings - disable ASCII escaping so non-ASCII characters display directly
    JSON_AS_ASCII = False
    
    # LLM settings (OpenAI format)
    LLM_API_KEY = os.environ.get('LLM_API_KEY')
    LLM_BASE_URL = os.environ.get('LLM_BASE_URL', 'https://api.openai.com/v1')
    LLM_MODEL_NAME = os.environ.get('LLM_MODEL_NAME', 'gpt-4o-mini')
    
    LLM_TIMEOUT_SECONDS = float(os.environ.get('LLM_TIMEOUT_SECONDS', '120'))
    LLM_MAX_RETRIES = int(os.environ.get('LLM_MAX_RETRIES', '2'))
    # Output cap for persona and simulation-config generation calls
    LLM_MAX_OUTPUT_TOKENS = int(os.environ.get('LLM_MAX_OUTPUT_TOKENS', '8192'))

    # Extra Host header values to accept (comma-separated). localhost, 127.0.0.1,
    # [::1] and the hosts of SOCIMORROW_ALLOWED_ORIGINS are always accepted.
    # Not named TRUSTED_HOSTS: Flask would enforce that key on /health too.
    ALLOWED_HOSTS = tuple(
        x.strip() for x in os.environ.get('TRUSTED_HOSTS', '').split(',') if x.strip()
    )

    # Request bounds
    MAX_ROUNDS_LIMIT = int(os.environ.get('MAX_ROUNDS_LIMIT', '1000'))
    MAX_FILE_SIZE = int(os.environ.get('MAX_FILE_SIZE_MB', '20')) * 1024 * 1024
    MAX_PDF_PAGES = int(os.environ.get('MAX_PDF_PAGES', '300'))
    MAX_EXTRACTED_CHARS = int(os.environ.get('MAX_EXTRACTED_CHARS', '2000000'))

    # Zep settings
    ZEP_API_KEY = os.environ.get('ZEP_API_KEY')
    
    # File upload settings
    MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50MB
    UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), '../uploads')
    ALLOWED_EXTENSIONS = {'pdf', 'md', 'txt', 'markdown'}
    
    # Text processing settings
    DEFAULT_CHUNK_SIZE = 500  # default chunk size
    DEFAULT_CHUNK_OVERLAP = 50  # default overlap size
    
    # OASIS simulation settings
    OASIS_DEFAULT_MAX_ROUNDS = int(os.environ.get('OASIS_DEFAULT_MAX_ROUNDS', '10'))
    OASIS_SIMULATION_DATA_DIR = os.path.join(os.path.dirname(__file__), '../uploads/simulations')
    
    # Actions available on OASIS platforms
    OASIS_TWITTER_ACTIONS = [
        'CREATE_POST', 'LIKE_POST', 'REPOST', 'FOLLOW', 'DO_NOTHING', 'QUOTE_POST'
    ]
    OASIS_REDDIT_ACTIONS = [
        'LIKE_POST', 'DISLIKE_POST', 'CREATE_POST', 'CREATE_COMMENT',
        'LIKE_COMMENT', 'DISLIKE_COMMENT', 'SEARCH_POSTS', 'SEARCH_USER',
        'TREND', 'REFRESH', 'DO_NOTHING', 'FOLLOW', 'MUTE'
    ]
    
    # Report Agent settings
    REPORT_AGENT_MAX_TOOL_CALLS = int(os.environ.get('REPORT_AGENT_MAX_TOOL_CALLS', '5'))
    REPORT_AGENT_MAX_REFLECTION_ROUNDS = int(os.environ.get('REPORT_AGENT_MAX_REFLECTION_ROUNDS', '2'))
    REPORT_AGENT_TEMPERATURE = float(os.environ.get('REPORT_AGENT_TEMPERATURE', '0.5'))
    
    @classmethod
    def validate(cls) -> list[str]:
        """Validate required configuration"""
        errors: list[str] = []
        if bool(cls.ACCESS_USERNAME) != bool(cls.ACCESS_PASSWORD):
            errors.append("Set both SOCIMORROW_USERNAME and SOCIMORROW_PASSWORD, or neither for local use.")
        if not cls.LLM_API_KEY:
            errors.append("LLM_API_KEY is not configured")
        if not cls.ZEP_API_KEY:
            errors.append("ZEP_API_KEY is not configured")
        if os.environ.get("ZEP_API_URL"):
            errors.append("ZEP_API_URL is not supported; SociMorrow connects only to Zep Cloud")
        if cls.DEBUG:
            import warnings
            warnings.warn("Flask DEBUG mode is enabled. Do not use in production.", RuntimeWarning)
        return errors
