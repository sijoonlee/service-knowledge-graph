import json
import logging
from pathlib import Path
import lancedb
from app.config import Settings
from app.embedder import Embedder, create_knowledge_rows
from app.models import ServiceSpec

logger = logging.getLogger(__name__)


class SearchResult:
    def __init__(self, row: dict, distance: float):
        self.id = row.get("id")
        self.entity_type = row.get("entity_type")
        self.service_name = row.get("service_name")
        self.team = row.get("team")
        self.text = row.get("text")
        self.metadata = json.loads(row.get("metadata", "{}"))
        self.score = 1.0 / (1.0 + distance)

    def __repr__(self):
        return f"SearchResult({self.entity_type}: {self.service_name}, score={self.score:.2f})"


def build_store(specs: list[ServiceSpec], settings: Settings) -> None:
    logger.info(f"Building knowledge store at {settings.db_path}")

    embedder = Embedder(settings.embedding_model)
    rows, texts = create_knowledge_rows(specs)

    logger.info(f"Generated {len(rows)} knowledge rows")
    embeddings = embedder.embed_batch(texts, batch_size=64)

    for i, row in enumerate(rows):
        row["vector"] = embeddings[i]

    db = lancedb.connect(str(settings.db_path))
    try:
        db.drop_table(settings.table_name, ignore_missing=True)
    except Exception as e:
        logger.warning(f"Could not drop table: {e}")

    logger.info(f"Writing {len(rows)} rows to LanceDB")
    db.create_table(settings.table_name, data=rows)
    logger.info("Knowledge store built successfully")

    cache_path = Path(settings.db_path) / "graph.cache"
    if cache_path.exists():
        try:
            cache_path.unlink()
            logger.info("Cleared graph cache")
        except Exception as e:
            logger.warning(f"Could not clear cache: {e}")


def open_store(settings: Settings) -> lancedb.db.Table:
    db = lancedb.connect(str(settings.db_path))
    try:
        table = db.open_table(settings.table_name)
        logger.info(f"Opened LanceDB table '{settings.table_name}'")
        return table
    except Exception as e:
        logger.error(f"Failed to open LanceDB table: {e}")
        raise


def search_semantic(
    table: lancedb.db.Table,
    query_embedding: list[float],
    limit: int = 10,
    entity_type: str = None,
    team: str = None,
    service: str = None,
) -> list[SearchResult]:
    filters = []
    if entity_type:
        filters.append(f"entity_type = '{entity_type}'")
    if team:
        filters.append(f"team = '{team}'")
    if service:
        filters.append(f"service_name = '{service}'")

    where_clause = " AND ".join(filters) if filters else None

    try:
        query = table.search(query_embedding).limit(limit)
        if where_clause:
            query = query.where(where_clause)
        results = query.to_list()
        return [SearchResult(row, row.get("_distance", 0.0)) for row in results]
    except Exception as e:
        logger.error(f"Search failed: {e}")
        return []
