import logging
from pathlib import Path
from sentence_transformers import SentenceTransformer
from app.models import ServiceSpec

logger = logging.getLogger(__name__)


class Embedder:
    def __init__(self, model_name: str):
        model_path = Path(model_name)

        if model_path.exists():
            logger.info(f"Loading embedding model from: {model_name}")
            self.model = SentenceTransformer(model_name)
        else:
            logger.info(f"Model not found locally. Downloading: {model_name}")
            hf_model_name = "sentence-transformers/all-MiniLM-L6-v2"
            model_path.parent.mkdir(parents=True, exist_ok=True)
            self.model = SentenceTransformer(hf_model_name)
            logger.info(f"Saving model to: {model_name}")
            self.model.save(str(model_path))
            logger.info(f"Model saved. Future runs will load locally.")

        self.model_name = model_name

    def embed_batch(self, texts: list[str], batch_size: int = 64) -> list[list[float]]:
        logger.info(f"Embedding {len(texts)} texts with batch_size={batch_size}")
        embeddings = self.model.encode(texts, batch_size=batch_size, show_progress_bar=True)
        return embeddings.tolist()


def create_knowledge_rows(specs: list[ServiceSpec]) -> tuple[list[dict], list[str]]:
    rows = []
    texts = []

    for spec in specs:
        svc_text = f"{spec.name}: {spec.description}. Team: {spec.team}. Language: {spec.language}."
        rows.append({
            "id": f"svc:{spec.name}",
            "entity_type": "service",
            "service_name": spec.name,
            "team": spec.team,
            "text": svc_text,
            "metadata": '{}',
        })
        texts.append(svc_text)

        for route in spec.inbound.http_routes:
            route_text = f"{spec.name} {route.method} {route.path}: {route.description}"
            rows.append({
                "id": f"route:{spec.name}:{route.method}:{route.path}",
                "entity_type": "http_route",
                "service_name": spec.name,
                "team": spec.team,
                "text": route_text,
                "metadata": f'{{"method": "{route.method}", "path": "{route.path}", "auth": "{route.auth or ""}"}}',
            })
            texts.append(route_text)

        for listener in spec.inbound.kafka_listeners:
            listener_text = f"{spec.name} listens to {listener.topic}: {listener.description}"
            rows.append({
                "id": f"listener:{spec.name}:{listener.topic}",
                "entity_type": "kafka_listener",
                "service_name": spec.name,
                "team": spec.team,
                "text": listener_text,
                "metadata": f'{{"topic": "{listener.topic}", "group": "{listener.group}"}}',
            })
            texts.append(listener_text)

        for job in spec.inbound.cron_jobs:
            job_text = f"{spec.name} cron {job.name} ({job.schedule}): {job.description}"
            rows.append({
                "id": f"job:{spec.name}:{job.name}",
                "entity_type": "cron_job",
                "service_name": spec.name,
                "team": spec.team,
                "text": job_text,
                "metadata": f'{{"name": "{job.name}", "schedule": "{job.schedule}"}}',
            })
            texts.append(job_text)

        for publish in spec.outbound.kafka_publishes:
            consumers_str = ", ".join(publish.consumers) if publish.consumers else "none"
            publish_text = f"{spec.name} publishes {publish.topic}, consumed by {consumers_str}"
            rows.append({
                "id": f"publish:{spec.name}:{publish.topic}",
                "entity_type": "kafka_publish",
                "service_name": spec.name,
                "team": spec.team,
                "text": publish_text,
                "metadata": f'{{"topic": "{publish.topic}", "consumers": "{consumers_str}"}}',
            })
            texts.append(publish_text)

        for call in spec.outbound.rest_calls:
            paths_str = ", ".join(call.paths)
            call_text = f"{spec.name} calls {call.target}: {paths_str}. Criticality: {call.criticality or 'normal'}"
            rows.append({
                "id": f"call:{spec.name}:{call.target}",
                "entity_type": "rest_call",
                "service_name": spec.name,
                "team": spec.team,
                "text": call_text,
                "metadata": f'{{"target": "{call.target}", "paths": "{paths_str}", "criticality": "{call.criticality or ""}"}}',
            })
            texts.append(call_text)

    return rows, texts
