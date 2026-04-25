import logging
from pathlib import Path
import yaml
from app.models import ServiceSpec

logger = logging.getLogger(__name__)


def parse_file(path: Path) -> ServiceSpec | None:
    try:
        with open(path, "r") as f:
            content = f.read()
        data = yaml.safe_load(content)
        if not data:
            logger.warning(f"Empty YAML in {path}")
            return None
        data["source_file"] = str(path)
        return ServiceSpec(**data)
    except Exception as e:
        logger.warning(f"Failed to parse {path}: {e}")
        return None


def load_all(data_dir: Path) -> list[ServiceSpec]:
    if not data_dir.exists():
        logger.warning(f"Data directory {data_dir} does not exist")
        return []

    specs = []
    for md_file in sorted(data_dir.glob("**/*.md")):
        spec = parse_file(md_file)
        if spec:
            specs.append(spec)
            logger.info(f"Parsed {spec.name} from {md_file.name}")

    logger.info(f"Loaded {len(specs)} services")
    return specs
