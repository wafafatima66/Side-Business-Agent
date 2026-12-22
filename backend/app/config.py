"""App settings, read from the .env file at the repo root (or backend/.env)."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=("../.env", ".env", "host.env", "../host.env"), extra="ignore")

    # Which provider serves the model: "ollama" (free, local), "openrouter" (free tier),
    # "anthropic" (Claude API) or "bedrock" (Claude on AWS).
    llm_provider: str = "openrouter"

    # Ollama (free, runs on your laptop)
    ollama_url: str = "http://localhost:11434"
    ollama_model_fast: str = "qwen2.5:7b"
    ollama_model_smart: str = "qwen2.5:7b"
    ollama_num_ctx: int = 16384

    # OpenRouter (free ":free" models, daily limits)
    openrouter_api_key: str | None = None
    openrouter_model_fast: str = "z-ai/glm-5.3:free"
    openrouter_model_smart: str = "z-ai/glm-5.3:free"
    openrouter_model_backup: str = "google/gemma-4-31b-it:free,nvidia/nemotron-3.5-super-vl:free"  # tried in order

    anthropic_api_key: str | None = None
    aws_region: str = "us-east-1"

    # Model routing: "smart" for writing and design, "fast" for cheap steps.
    # Default tier for every agent. "fast" = Haiku (cheapest); "smart" = Sonnet.
    default_tier: str = "fast"
    # If a fast-model draft comes back broken, retry once with the smart model.
    fallback_to_smart: bool = True
    # Hard monthly cap in USD. New runs are refused once this month's spend reaches it.
    monthly_budget_usd: float = 20.0

    model_smart: str = "claude-sonnet-5-5"
    model_fast: str = "claude-haiku-5-5"
    bedrock_model_smart: str = "global.anthropic.claude-sonnet-5-5"
    bedrock_model_fast: str = "global.anthropic.claude-haiku-5-5"

    # SQLite works with no setup; docker-compose switches this to Postgres + pgvector.
    database_url: str = "sqlite:///./data/app.db"
    # On the web host: the database's details one by one, so a password can hold any character. They win over database_url.
    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = ""
    db_user: str = ""
    db_password: str = ""
    media_dir: str = "./data/media"
    skills_dir: str = "app/skills"

    # Analytics connections, all read-only (see connectors.py). Empty means not connected yet.
    google_key_file: str = "./data/google-key.json"
    play_bucket: str = ""
    instagram_token_product_shelf: str = ""
    instagram_token_patchlet: str = ""
    instagram_token_fun_factory: str = ""
    instagram_token_store: str = "./data/instagram-tokens.json"
    # "Sign in with Google" for Search Console (see google_signin.py)
    google_oauth_client_file: str = "./data/google-oauth-client.json"
    google_user_file: str = "./data/google-user.json"

    # The online dashboard: website-api/main.py turns this on. It then needs a password (see login.py).
    hosted: bool = False
    dashboard_password_hash: str = ""

    # Secret that a website's server sends with contact form messages (see public_api.py)
    code_craft_space_api_key: str = ""
    product_shelf_api_key: str = ""
    # The website API on the web host (see website.py). Empty: the dashboard uses its own database.
    website_api_url: str = ""
    website_admin_key: str = ""
    # Where "website deploy" uploads that API over SSH
    deploy_ssh: str = ""  # username@server
    deploy_port: int = 22
    deploy_key: str = ""  # path of the private key file
    deploy_site: str = ""  # sidebusiness-ai-agent.fatimaamir.com

    github_token: str | None = None  # optional, raises GitHub API rate limits
    enable_scheduler: bool = True
    timezone: str = "Asia/Dhaka"


settings = Settings()
