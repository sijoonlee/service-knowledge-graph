import logging
import pickle
from pathlib import Path
import networkx as nx
import lancedb
from app.parser import load_all
from app.graph import (
    build_graph,
    get_service_dependencies,
    get_topic_consumers,
    get_topic_producers,
    get_services_by_team,
    find_path,
    get_downstream_impact,
    build_mermaid_graph,
    find_cycles_around_service,
    build_mermaid_cycle,
)
from app.store import open_store, search_semantic
from app.embedder import Embedder
from app.config import Settings

logger = logging.getLogger(__name__)


class EnrichedResult:
    def __init__(self, search_result, graph_context: str = ""):
        self.search_result = search_result
        self.graph_context = graph_context

    def __repr__(self):
        return f"{self.search_result.entity_type}: {self.search_result.service_name}\n  {self.search_result.text}\n  Context: {self.graph_context}"


class SearchEngine:
    def __init__(self, settings: Settings):
        self.settings = settings
        logger.info("Initializing SearchEngine")

        cache_path = Path(settings.db_path) / "graph.cache"

        if self._cache_is_valid(cache_path, settings.data_dir):
            logger.info("Loading graph from cache")
            self.specs, self.graph = self._load_cache(cache_path)
        else:
            logger.info("Building graph from service files")
            self.specs = load_all(settings.data_dir)
            self.graph = build_graph(self.specs)
            self._save_cache(cache_path, self.specs, self.graph)

        self.embedder = Embedder(settings.embedding_model)

        try:
            self.table = open_store(settings)
        except Exception as e:
            logger.error(f"Could not open knowledge store: {e}")
            self.table = None

        logger.info("SearchEngine initialized")

    def _cache_is_valid(self, cache_path: Path, data_dir: Path) -> bool:
        if not cache_path.exists():
            return False

        cache_mtime = cache_path.stat().st_mtime
        for md_file in Path(data_dir).glob("**/*.md"):
            if md_file.stat().st_mtime > cache_mtime:
                return False
        return True

    def _save_cache(self, cache_path: Path, specs, graph):
        try:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            with open(cache_path, "wb") as f:
                pickle.dump((specs, graph), f)
            logger.info(f"Graph cached to {cache_path}")
        except Exception as e:
            logger.warning(f"Could not cache graph: {e}")

    def _load_cache(self, cache_path: Path):
        try:
            with open(cache_path, "rb") as f:
                return pickle.load(f)
        except Exception as e:
            logger.warning(f"Could not load cache: {e}")
            return None, None

    def semantic_search(
        self,
        query: str,
        limit: int = 10,
        entity_type: str = None,
        team: str = None,
        service: str = None,
    ):
        if not self.table:
            logger.warning("Knowledge store not available")
            return []

        logger.info(f"Semantic search: {query}")
        query_embedding = self.embedder.embed_batch([query])[0]
        return search_semantic(self.table, query_embedding, limit, entity_type, team, service)

    def search_with_graph_context(self, query: str, limit: int = 5):
        results = self.semantic_search(query, limit, entity_type="service")
        enriched = []

        for result in results:
            try:
                deps = get_service_dependencies(self.graph, result.service_name)
                context_parts = []
                if deps["calls"]:
                    context_parts.append(f"calls: {', '.join(deps['calls'][:3])}")
                if deps["publishes"]:
                    context_parts.append(f"publishes: {', '.join(deps['publishes'][:2])}")
                if deps["listens_to"]:
                    context_parts.append(f"listens: {', '.join(deps['listens_to'][:2])}")
                context = " | ".join(context_parts) if context_parts else "no dependencies"
            except Exception as e:
                context = f"(error: {e})"

            enriched.append(EnrichedResult(result, context))

        return enriched

    def who_consumes(self, topic: str):
        return get_topic_consumers(self.graph, topic)

    def who_produces(self, topic: str):
        return get_topic_producers(self.graph, topic)

    def what_depends_on(self, service: str):
        return get_service_dependencies(self.graph, service)

    def what_calls_service(self, service: str):
        callers = []
        target_id = f"svc:{service}"
        if not self.graph.has_node(target_id):
            raise ValueError(f"Service '{service}' not found")

        for src, dst, data in self.graph.in_edges(target_id, data=True):
            if data.get("edge_type") == "calls":
                caller_name = src.split(":", 1)[1]
                callers.append(caller_name)

        return callers

    def dependency_path(self, from_service: str, to_service: str):
        return find_path(self.graph, from_service, to_service)

    def downstream_impact(self, service: str, depth: int = 2):
        return get_downstream_impact(self.graph, service, depth)

    def mermaid_graph(self, service: str, depth: int = 2):
        return build_mermaid_graph(self.graph, service, depth)

    def find_cycles(self, service: str, depth: int = 2):
        cycles = find_cycles_around_service(self.graph, service, depth)
        return [(cycle, build_mermaid_cycle(cycle)) for cycle in cycles]

    def services_by_team(self, team: str):
        return get_services_by_team(self.graph, team)

    def get_service_spec(self, service_name: str):
        for spec in self.specs:
            if spec.name == service_name:
                return spec
        raise ValueError(f"Service '{service_name}' not found")

    def list_services(self, team: str = None, language: str = None):
        result = self.specs
        if team:
            result = [s for s in result if s.team == team]
        if language:
            result = [s for s in result if s.language == language]
        return sorted(result, key=lambda s: s.name)
