# Design: knowledge-store v0.1.0

## System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                      knowledge-store CLI                         │
│                         (app/cli.py)                             │
│  [index] [search] [show] [list-services] [graph queries]        │
└────────────────────────────────────────────────────────────────┘
                                 │
                    ┌────────────┼────────────┐
                    │            │            │
         ┌──────────▼──┐  ┌──────▼──┐  ┌────▼──────────┐
         │   Parser    │  │  Graph  │  │  SearchEngine │
         │ (parser.py) │  │(graph.py)  │ (search.py)   │
         └──────┬──────┘  └──┬───┬──┘  └────┬──────────┘
                │            │   │           │
    ┌───────────▼┐   ┌───────▼┐ │      ┌─────▼──────┐
    │  YAML      │   │Network │ │      │ Embedder   │
    │  Files     │   │  X     │ │      │(embedder.py)
    │  (.md)     │   │ Graph  │ │      └─────┬──────┘
    └────────────┘   │(DiGraph)  │           │
                     └────────┬──┘      ┌────▼──────┐
                              │        │HuggingFace │
                     ┌────────▼────┐   │ Sentence   │
                     │  Traversal  │   │Transformers
                     │  Queries    │   └────────────┘
                     └─────────────┘
                              │
                     ┌────────▼─────────┐
                     │ LanceDB          │
                     │ Vector Store     │
                     │ (.cache/)      │
                     └──────────────────┘

Data flow:
  1. CLI reads YAML files via Parser → ServiceSpec objects
  2. Parser output → Graph builder creates NetworkX DiGraph (service/topic/route nodes)
  3. Parser output → Embedder generates embeddings, writes to LanceDB
  4. CLI queries either Graph (for traversal) or LanceDB (for semantic search)
```

---

## Tech Stack

| Category | Choice | Version | Rationale |
|----------|--------|---------|-----------|
| Language | Python | 3.11+ | Type-safe with Pydantic validation (Req 1.1, 1.2) |
| CLI Framework | Typer | 0.24.2 | Auto-generates help, enforces argument validation (Req 6.1, 6.2) |
| Graph | NetworkX | 3.6.1 | Dependency traversal, shortest path (Req 3.1-3.3, 5.2) |
| Validation | Pydantic | 2.13.3 | Schema validation for YAML parsing (Req 1.1) |
| Settings | pydantic-settings | 2.14.0 | Environment variable config (Req 2.3 NFR) |
| Embeddings | sentence-transformers | 5.4.1 | Pre-trained MiniLM model, semantic search (Req 2.1-2.3) |
| Vector DB | LanceDB | 0.30.2 | Local, serverless, fast vector search (Req 2.1-2.3) |
| YAML Parser | PyYAML | 6.0.3 | Service description format parsing (Req 1.1) |
| Output Formatting | Rich | 15.0.0 | Formatted tables and colored output (Req 6.1, 6.2 NFR) |
| Dependency Management | uv | (user choice) | Fast virtual environment and package management |

---

## Component Design

### Component Hierarchy

```
app/
├── __init__.py
│   └── Package exports (ServiceSpec, Embedder, SearchEngine, etc.)
│
├── models.py
│   └── Pydantic data classes:
│       ├── HttpRoute, KafkaListener, CronJob
│       ├── KafkaPublish, RestCall
│       ├── InboundConfig, OutboundConfig
│       └── ServiceSpec (top-level service definition)
│
├── config.py
│   └── Settings (BaseSettings):
│       ├── data_dir, db_path, table_name
│       ├── embedding_model, embedding_dim
│       └── default_search_limit
│
├── parser.py
│   ├── parse_file(path) → ServiceSpec | None
│   │   └── Reads .md file, YAML safe_load, validates via Pydantic
│   └── load_all(data_dir) → list[ServiceSpec]
│       └── glob **/*.md, calls parse_file on each, fail-soft on errors
│
├── graph.py
│   ├── build_graph(specs) → nx.DiGraph
│   │   └── Creates nodes (svc:*, route:*, topic:*, job:*)
│   │   └── Creates edges (has_route, listens, publishes, calls, consumed_by)
│   ├── get_service_dependencies(g, name) → dict
│   ├── get_topic_consumers(g, topic) → list[str]
│   ├── get_topic_producers(g, topic) → list[str]
│   ├── get_services_by_team(g, team) → list[str]
│   ├── find_path(g, from_svc, to_svc) → list[str]
│   └── get_downstream_impact(g, service, depth) → list[str]
│
├── embedder.py
│   ├── Embedder class
│   │   ├── __init__(model_name)
│   │   │   └── Loads from local path OR downloads from HF and saves
│   │   └── embed_batch(texts, batch_size) → list[list[float]]
│   │       └── Batched encoding with sentence-transformers
│   └── create_knowledge_rows(specs) → (list[dict], list[str])
│       └── Generates 1 row per entity (service, route, topic, job, publish, call)
│       └── Returns (rows_with_metadata, texts_for_embedding)
│
├── store.py
│   ├── SearchResult class (wraps LanceDB row + metadata parsing)
│   ├── build_store(specs, settings)
│   │   └── Calls create_knowledge_rows, embed_batch, writes to LanceDB
│   ├── open_store(settings) → lancedb.Table
│   └── search_semantic(table, query_embedding, limit, filters) → list[SearchResult]
│       └── LanceDB vector search with optional WHERE filters
│
├── search.py
│   └── SearchEngine class (facade)
│       ├── __init__(settings)
│       │   └── Initializes parser, graph, embedder, LanceDB table
│       ├── semantic_search(...) → list[SearchResult]
│       ├── search_with_graph_context(...) → list[EnrichedResult]
│       ├── who_consumes(topic), who_produces(topic)
│       ├── what_depends_on(service), what_calls_service(service)
│       ├── dependency_path(from, to), downstream_impact(service, depth)
│       ├── services_by_team(team), get_service_spec(name)
│       └── list_services(team, language)
│
└── cli.py
    └── Typer app with commands:
        ├── index(...) → calls build_store
        ├── search(...) → calls semantic_search, displays table
        ├── show(service_name) → calls get_service_spec, formats spec
        ├── list_services(...) → displays table
        ├── who_consumes/who_produces(topic)
        ├── depends_on(service), called_by(service)
        ├── path(from, to), impact(service, depth)
        └── team(team_name)
```

---

## Key Data Models

### ServiceSpec (app/models.py)

```python
class ServiceSpec(BaseModel):
    name: str                          # e.g., "order-service"
    team: str                          # e.g., "checkout"
    language: str                      # e.g., "Go"
    repo: str                          # e.g., "github.com/org/order-service"
    description: str                   # Human-readable purpose
    inbound: InboundConfig             # HTTP routes, Kafka listeners, cron jobs
    outbound: OutboundConfig           # Kafka publishes, REST calls
    source_file: Optional[str]         # Injected by parser
```

### InboundConfig (app/models.py)

```python
class InboundConfig(BaseModel):
    http_routes: list[HttpRoute]
    kafka_listeners: list[KafkaListener]
    cron_jobs: list[CronJob]
```

### HttpRoute (app/models.py)

```python
class HttpRoute(BaseModel):
    method: str                        # "POST", "GET", "PATCH", etc.
    path: str                          # "/orders", "/orders/{id}", etc.
    auth: Optional[str]                # "jwt", "oauth", etc.
    description: str                   # Capability description
```

### KafkaListener (app/models.py)

```python
class KafkaListener(BaseModel):
    topic: str                         # "payment.completed"
    group: str                         # Consumer group ID
    description: str                   # What this handler does
```

### OutboundConfig (app/models.py)

```python
class OutboundConfig(BaseModel):
    kafka_publishes: list[KafkaPublish]
    rest_calls: list[RestCall]
```

### KafkaPublish (app/models.py)

```python
class KafkaPublish(BaseModel):
    topic: str                         # "order.created"
    schema_file: Optional[str]         # Path to schema (alias: "schema" in YAML)
    consumers: list[str]               # ["notification-service", "analytics-service"]
```

### RestCall (app/models.py)

```python
class RestCall(BaseModel):
    target: str                        # Target service name
    paths: list[str]                   # ["GET /stock/{sku}", "POST /reserve"]
    criticality: Optional[str]         # "critical", "high", etc.
    contract: Optional[str]            # Path to OpenAPI spec
```

---

## Data Flow

### Indexing Flow (knowledge-store index)

```
YAML files (.md)
      │
      ▼
parser.load_all() ─────────────────────────────────────┐
      │ [ServiceSpec list]                             │
      │                                               │
      ├──────────────────────┐                        │
      │                      │                        │
      ▼                      ▼                        ▼
graph.build_graph()  embedder.create_knowledge_rows() │
      │                      │                        │
      │ [NetworkX DiGraph]   │ (rows, texts)          │
      │                      │                        │
      │                      ▼                        │
      │             embedder.embed_batch()            │
      │                      │                        │
      │                      │ [embeddings]           │
      │                      │                        │
      │                      ▼                        │
      │             store.build_store()               │
      │                      │                        │
      │                      ▼                        │
      │              LanceDB table                    │
      │              (.cache/knowledge)             │
      └──────────────────────────────────────────────┘
```

### Search Flow (knowledge-store search "order")

```
Query string: "order"
      │
      ▼
embedder.embed_batch(["order"])
      │
      │ [query_embedding: 384-dim float vector]
      ▼
LanceDB.search(query_embedding)
      │  .where(filters)  ← optional: entity_type, team, service
      │  .limit(n)
      ▼
[SearchResult objects]
      │
      ▼
Rich table formatter
      │
      ▼
Console output
```

### Graph Query Flow (knowledge-store depends-on order-service)

```
Service name: "order-service"
      │
      ▼
graph.get_service_dependencies()
      │
      ├─ svc:order-service node
      │  ├─ out_edges with edge_type="calls" → [svc:inventory-service, svc:payment-service]
      │  ├─ out_edges with edge_type="listens" → [topic:payment.completed, topic:inventory.reserved]
      │  └─ out_edges with edge_type="publishes" → [topic:order.created, topic:order.cancelled]
      │
      ▼
{"calls": ["inventory-service", "payment-service"],
 "listens_to": ["payment.completed", "inventory.reserved"],
 "publishes": ["order.created", "order.cancelled"]}
      │
      ▼
Formatted output (grouped lists)
```

---

## File Structure

```
service-knowledge-store/
├── pyproject.toml                      # Build config, dependencies, CLI entry point
├── README.md                           # (not present, could be added)
│
├── app/                                # Main package
│   ├── __init__.py                     # Package exports
│   ├── cli.py                          # Typer CLI app (11 commands)
│   ├── config.py                       # Settings class (BaseSettings)
│   ├── models.py                       # Pydantic models (6 classes)
│   ├── parser.py                       # YAML parsing (2 functions)
│   ├── graph.py                        # NetworkX operations (6 functions)
│   ├── embedder.py                     # Sentence-transformers wrapper (2 classes/funcs)
│   ├── store.py                        # LanceDB operations (3 functions, 1 class)
│   └── search.py                       # Unified SearchEngine facade (1 class)
│
├── data/
│   └── services/                       # User-provided service descriptions
│       └── order-service.md            # Example service (YAML format)
│
├── spec/                               # Documentation (created by reverse-spec)
│   ├── requirements-0.1.0.md           # What the service does
│   └── design-0.1.0.md                 # How it does it (this file)
│
├── models/                             # Local embedding model (created at runtime)
│   └── all-MiniLM-L6-v2/               # Cached sentence-transformers model (88MB)
│       ├── model.safetensors
│       ├── tokenizer.json
│       ├── config.json
│       └── ...
│
├── .cache/                           # Vector database (created at runtime)
│   └── knowledge/                      # LanceDB table with 12 rows per service
│
└── .venv/                              # Python virtual environment (created via uv venv)
```

---

## Notable Decisions / Deviations

### 1. In-Memory Graph, Not Persisted
- **Decision**: NetworkX DiGraph is rebuilt from YAML on every command (not persisted to disk)
- **Rationale**: For 50 services, rebuild is <1s and avoids stale state. Trades computation for simplicity.
- **Trade-off**: Slower than cached graph, but guarantees consistency with YAML files

### 2. Granular Embeddings (Per-Entity, Not Per-Service)
- **Decision**: 12 knowledge rows per service (service + routes + topics + jobs + publishes + calls), not 1 row per service
- **Rationale**: Allows semantic search to surface specific routes ("find the auth endpoint") not just services. Requirement 2.1-2.3 demand this granularity.
- **Trade-off**: Higher embedding storage (12x rows) but much better search UX

### 3. LanceDB Table Recreation on Index (Not Incremental Upsert)
- **Decision**: `index` command drops and recreates the LanceDB table, not incremental upsert
- **Rationale**: Simpler implementation, no need for row deduplication logic. For 50 services (~600 rows), rebuild is fast.
- **Trade-off**: Cannot incrementally add single services; must re-index all

### 4. Fail-Soft Parser (Skip Invalid Files)
- **Decision**: Invalid service description files are logged as warnings and skipped; indexing continues
- **Rationale**: Requirement 1.1 specifies fail-soft behavior to ensure one bad file doesn't halt the entire index
- **Trade-off**: Could miss errors if a file is silently skipped; mitigated by clear logging

### 5. Model Auto-Download with Local Fallback
- **Decision**: Embedder checks if local path exists; if missing, downloads from HuggingFace Hub; if present, loads from disk
- **Rationale**: Requirement 1.2 demands frictionless first-run setup while supporting offline operation after first download
- **Trade-off**: First run requires internet; subsequent runs are fast and offline

### 6. CLI-Only, No REST API
- **Decision**: Only Typer CLI provided, no web API or REST interface
- **Rationale**: Requirements focus on command-line queries. REST API would double implementation scope.
- **Trade-off**: Not suitable for programmatic access; CLI is intended for scripts and manual exploration

### 7. Package Name "app" Instead of "knowledge-store"
- **Decision**: Python package is named `app/`, not `knowledge_store/`
- **Rationale**: User preference for shorter naming during development
- **Trade-off**: Package name doesn't match project name; clarified in `pyproject.toml` scripts entry point

---

## Quality Check

✓ Every design element traces to a requirement or an observed code fact  
✓ File structure matches what actually exists on disk  
✓ Data models match actual Pydantic classes (no invented fields)  
✓ Tech stack table includes justification for each choice  
✓ Notable Decisions / Deviations section present and explains trade-offs
