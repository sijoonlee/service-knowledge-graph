# Requirements: knowledge-store v0.1.0

## Overview

A microservice knowledge store that ingests YAML service descriptions, builds a dependency graph, and supports both semantic and structural queries about microservice ecosystems. Serves as a single source of truth for service topology, dependencies, and capabilities.

---

## User Stories

### File Ingestion & Indexing

**Story 1.1: Index service descriptions from YAML files**
- As a DevOps engineer, I want to run `knowledge-store index` to rebuild the knowledge graph and embeddings, so that changes to service descriptions are reflected in the system.
- Acceptance Criteria:
  - Command reads all `.md` files from `data_dir` (configurable, default `./data/services/`)
  - Each file contains YAML with service metadata (name, team, language, repo, description, inbound, outbound)
  - Parser validates YAML against ServiceSpec schema (Pydantic v2)
  - Invalid files are logged as warnings and skipped (fail-soft behavior)
  - 12 knowledge entities are generated per service: 1 service node + HTTP routes + Kafka listeners + cron jobs + Kafka publishes + REST calls
  - Embeddings are generated via HuggingFace sentence-transformers (all-MiniLM-L6-v2, 384-dim)
  - Embeddings are stored in LanceDB table named "knowledge" at `db_path` (default `./.cache/`)
  - Log output shows: services parsed, entities generated, embedding completion

**Story 1.2: Auto-download embedding model if not found locally**
- As a user, I want the model to automatically download on first run if `./models/all-MiniLM-L6-v2/` doesn't exist, so that setup is frictionless.
- Acceptance Criteria:
  - Embedder checks if embedding_model path exists before loading
  - If missing: downloads from HuggingFace Hub, saves to local path, logs progress
  - If present: loads from local path instantly without network access
  - Model directory is created automatically if it doesn't exist
  - Subsequent runs use cached model (no re-download)

---

### Semantic Search

**Story 2.1: Search services and entities semantically**
- As a platform engineer, I want to run `knowledge-store search "order processing"` to find relevant services and components, so that I can understand service topology without remembering exact names.
- Acceptance Criteria:
  - Search query is embedded using the same model as indexed entities
  - Results returned as list of (entity_type, service_name, text, score) tuples
  - Score is computed from vector distance (1 / (1 + distance))
  - Default limit is 10 results (configurable via `--limit`)
  - Results are displayed in Rich table format with Type, Service, Text, Score columns
  - Order is by score (descending)
  - No results returns "No results found" message

**Story 2.2: Filter semantic search by entity type**
- As a developer, I want to search only HTTP routes via `knowledge-store search "user auth" --type route`, so that I find only endpoints.
- Acceptance Criteria:
  - `--type` option filters by: service, http_route, kafka_listener, cron_job, kafka_publish, rest_call
  - Filter is applied at LanceDB query level via WHERE clause
  - Only matching entity types are returned
  - Invalid types are silently ignored (filter returns empty if type doesn't match any results)

**Story 2.3: Filter semantic search by team and service**
- As a team lead, I want to search only within my team via `knowledge-store search "payment" --team checkout`, so that results are scoped to my domain.
- Acceptance Criteria:
  - `--team` filters results where team matches the service's team
  - `--service` filters results to entities belonging to a specific service
  - Multiple filters are AND-combined at the LanceDB query level
  - Team and service names are case-sensitive

---

### Graph Queries: Dependencies

**Story 3.1: Find what a service depends on**
- As an architect, I want to run `knowledge-store depends-on order-service` to see all inbound and outbound dependencies, so that I can assess impact of changes.
- Acceptance Criteria:
  - Returns dict with keys: calls, listens_to, publishes
  - calls: list of service names that are called via REST
  - listens_to: list of Kafka topics this service consumes
  - publishes: list of Kafka topics this service produces
  - Output is formatted as grouped lists (Calls, Publishes to, Listens to) with bullet points
  - Unknown service raises ValueError with message "Service '{name}' not found"

**Story 3.2: Find what calls a service**
- As a developer, I want to run `knowledge-store called-by payment-service` to see which services depend on me, so that I understand the blast radius of breaking changes.
- Acceptance Criteria:
  - Returns list of service names that have a REST call edge pointing to the target service
  - Traverses in-edges on the DiGraph with edge_type="calls"
  - Unknown service raises ValueError
  - No callers returns empty list (displays "(none)")

**Story 3.3: Find dependency path between two services**
- As an SRE, I want to run `knowledge-store path order-service payment-service` to see if there's a direct or indirect dependency chain, so that I can trace incidents.
- Acceptance Criteria:
  - Uses NetworkX shortest_path on service nodes (svc:* edges only)
  - Returns list of service names in path order (e.g., [order-service, inventory-service, payment-service])
  - Path includes only service-to-service edges, filters out intermediate route/topic nodes
  - No path found returns empty list, displays "No path found from X to Y"
  - Unknown services raise ValueError

---

### Graph Queries: Topics

**Story 4.1: Find services consuming a Kafka topic**
- As a data engineer, I want to run `knowledge-store who-consumes order.created` to find all downstream consumers, so that I know who receives my events.
- Acceptance Criteria:
  - Returns list of service names with incoming "consumed_by" edges from the topic node
  - Topic nodes are deduplicated: topic:order.created is shared across all services
  - Unknown topic raises ValueError with message "Topic '{name}' not found"
  - Multiple consumers listed as bullet points

**Story 4.2: Find services producing a Kafka topic**
- As a platform engineer, I want to run `knowledge-store who-produces order.created` to find the authoritative producer, so that I know where to report schema issues.
- Acceptance Criteria:
  - Returns list of service names with outgoing "publishes" edges to the topic node
  - In most cases, exactly 1 producer; multiple producers are allowed
  - Unknown topic raises ValueError
  - Producers listed as bullet points

---

### Graph Queries: Organization

**Story 5.1: List all services owned by a team**
- As a team lead, I want to run `knowledge-store team checkout` to see all services my team owns, so that I can plan capacity and dependencies.
- Acceptance Criteria:
  - Returns sorted list of service names where team == argument
  - Case-sensitive match
  - No services found returns empty list (displays "(none)")
  - Services sorted alphabetically

**Story 5.2: Analyze downstream impact of a service failure**
- As an oncall engineer, I want to run `knowledge-store impact order-service --depth 2` to see which services are affected, so that I can prioritize incident response.
- Acceptance Criteria:
  - BFS traversal from service node following "calls" and "publishes" edges
  - For "publishes" edges, follows "consumed_by" edges from the topic node
  - Respects depth parameter (default 2); stops at specified depth
  - Returns sorted list of impacted service names (excluding the source service)
  - No impact returns empty list (displays "no downstream impact")

---

### Inspection & Listing

**Story 6.1: Display full service specification**
- As a developer, I want to run `knowledge-store show order-service` to see all routes, topics, and external calls for a service, so that I understand its complete surface area.
- Acceptance Criteria:
  - Retrieves ServiceSpec object by name (case-sensitive)
  - Displays in formatted sections: name/team/language/description, HTTP Routes, Kafka Listeners, Cron Jobs, Kafka Publishes, REST Calls
  - Each section shows only non-empty capability lists
  - Unknown service raises ValueError
  - Output uses Rich formatting with bold headers

**Story 6.2: List all services with optional filters**
- As a DevOps engineer, I want to run `knowledge-store list-services --team checkout` to see all services in my domain, so that I can manage them at scale.
- Acceptance Criteria:
  - Returns list of ServiceSpec objects sorted by name
  - `--team` filters by team name (case-sensitive)
  - `--language` filters by language (case-sensitive)
  - Multiple filters are AND-combined
  - Displays table with Name, Team, Language, Description (truncated to 50 chars)
  - No services found returns empty list message

---

## Non-Functional Requirements

### Performance
- Search latency: <100ms for queries under 10 results (after model is loaded)
- Index operation: <5 seconds for 50 services on CPU (model download not included)
- Model loading: ~2 seconds on first run per process (cached after)

### Reliability
- File parsing is fail-soft: invalid service descriptions are logged and skipped; entire index operation completes
- All graph queries raise ValueError with descriptive messages for unknown services/topics (never silently return empty)
- LanceDB table creation overwrites stale table on each index

### Deployment
- Runtime: Python 3.11+
- Single executable: `knowledge-store` CLI via Typer
- Configuration via environment variables (data_dir, db_path, embedding_model, etc.)
- All data is local: no external service dependencies required (after model download)

### Usability
- CLI uses Rich for formatted output (tables, colors)
- All commands support `--help`
- Error messages are human-readable and actionable
- No configuration files required; sensible defaults work out of the box

---

## Out of Scope

The service explicitly does NOT:

- Persist graph structure to disk (rebuilt from YAML on each run)
- Support incremental embedding updates (full reindex on `index` command)
- Provide a REST API or web UI (CLI only)
- Validate service descriptions against external contracts (only YAML schema)
- Track service versions or history (always current spec)
- Handle circular dependencies specially (treated as normal edges)
- Generate code or scaffolding from specs
- Support real-time event streaming or live topology updates

---

## Discrepancies

None identified. Code behavior matches intended design.

---

## Quality Check

✓ All capabilities have a user story  
✓ Acceptance criteria are verifiable (not subjective)  
✓ NFRs have measurable thresholds where visible in code/config  
✓ Out-of-scope items explicitly listed  
✓ No discrepancies found between code and intended behavior
