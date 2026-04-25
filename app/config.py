from pathlib import Path
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    data_dir: Path = Path("./data/services")
    db_path: Path = Path("./.cache")
    table_name: str = "knowledge"
    embedding_model: str = "./models/all-MiniLM-L6-v2"
    embedding_dim: int = 384
    default_search_limit: int = 10

    class Config:
        env_file = ".env"
