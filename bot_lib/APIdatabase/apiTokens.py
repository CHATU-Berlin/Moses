"""
API Tokens for MOSES API access.
Loads tokens from config or environment variables.
"""

from chatu.chatu_lib.config import Config


class APITokens:
    """
    Manages API tokens for MOSES API endpoints.
    Tokens are loaded from config.json or environment variables.
    """
    
    def __init__(self, bot_name: str = "mts"):
        """
        Initialize API tokens from config.
        
        Args:
            bot_name: Bot name to load config for (default: "mts")
        """
        config = Config(bot_name=bot_name)
        
        # Load from config, fallback to environment variables
        self.API_ROOT_MOSES_LIVE = config.get("moses_api_root_live") or config.get("moses_api_root") or ""
        self.API_TOKEN_MOSES_LIVE = config.get("moses_api_token_live") or config.get("moses_api_token") or ""
        
        self.API_ROOT_MOSES_DEMO = config.get("moses_api_root_demo") or ""
        self.API_TOKEN_MOSES_DEMO = config.get("moses_api_token_demo") or ""
        
        # If not in config, try environment variables
        import os
        if not self.API_ROOT_MOSES_LIVE:
            self.API_ROOT_MOSES_LIVE = os.getenv("MOSES_API_ROOT_LIVE", "")
        if not self.API_TOKEN_MOSES_LIVE:
            self.API_TOKEN_MOSES_LIVE = os.getenv("MOSES_API_TOKEN_LIVE", "")
        if not self.API_ROOT_MOSES_DEMO:
            self.API_ROOT_MOSES_DEMO = os.getenv("MOSES_API_ROOT_DEMO", "")
        if not self.API_TOKEN_MOSES_DEMO:
            self.API_TOKEN_MOSES_DEMO = os.getenv("MOSES_API_TOKEN_DEMO", "")

