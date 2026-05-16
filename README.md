# Knowledge Store

A microservice knowledge graph that understands service dependencies, routes, and events. Provides semantic search and structural queries across your entire microservice ecosystem.

## Overview

**Problem:** Managing 50+ microservices is complex. How do you find which service handles payments? What happens if inventory-service goes down? How do services communicate?

**Solution:** Knowledge Store parses YAML service descriptions, builds a dependency graph, and supports both semantic and structural queries about your services.

```
Service Descriptions (YAML) → Parser → Knowledge Graph (NetworkX)
                            ↓
                        Embeddings (HuggingFace) → Vector Store (LanceDB)
                        
                        ↓
                    CLI with 14 Commands
                    
  semantic_search        graph_queries        visualization
  "order processing" ←→ "who consumes      ← Mermaid diagrams
                        order.created"       Cycle detection
```

---

## Quick Start

### Installation with uv

```bash
# Clone the repo
git clone <repo>
cd service-knowledge-store

# Create virtual environment with uv
uv venv

# Activate it
source .venv/bin/activate  # on Linux/Mac
# or
.venv\Scripts\activate     # on Windows

# Install dependencies
uv pip install -e .
```

### First Run

```bash
# Index service descriptions (auto-downloads embedding model on first run)
uv run knowledge-store index

# Search services
uv run knowledge-store search "payment processing"

# Explore dependencies
uv run knowledge-store depends-on order-service
```

---

## Commands

### `knowledge-store index`

Rebuild the knowledge graph and embeddings from all `.md` files in `data/services/`.

**Auto-downloads the embedding model on first run** (~88MB), then caches it locally.

```bash
# Index all services (default paths)
uv run knowledge-store index

# Custom data directory
uv run knowledge-store index --data-dir ./my-services

# Custom database location
uv run knowledge-store index --db-path ./my-db
```

**Output:**
```
Parsed order-service from order-service.md
Parsed payment-service from payment-service.md
...
Loaded 11 services
Indexing 11 services...
Knowledge store built successfully
```

---

### Semantic Search

#### `knowledge-store search <query>`

Find services and capabilities by meaning, not exact names.

```bash
# Find anything about order processing
knowledge-store search "order processing"

# Find specific capabilities (routes, topics, jobs)
knowledge-store search "user authentication"

# Limit results
knowledge-store search "payment" --limit 5

# Filter by entity type
knowledge-store search "payment" --type route      # only HTTP routes
knowledge-store search "payment" --type kafka_listener  # only Kafka listeners

# Filter by team
knowledge-store search "payment" --team checkout

# Filter by service
knowledge-store search "refund" --service payment-service
```

**Example Output:**
```
                                 Search Results                                 
┏━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━┓
┃ Type           ┃ Service       ┃ Text                                ┃ Score ┃
┡━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━┩
│ http_route     │ payment-service  │ payment-service POST /payments...│ 0.62  │
│ rest_call      │ order-service    │ order-service calls payment-serv │ 0.59  │
│ kafka_listener │ payment-service  │ payment-service listens to order │ 0.58  │
└────────────────┴───────────────┴─────────────────────────────────────┴───────┘
```

---

### Service Inspection

#### `knowledge-store show <service-name>`

Display the full specification for a service.

```bash
knowledge-store show order-service
```

**Output:**
```
order-service
Team: checkout | Language: Go
Description: Manages order lifecycle from creation to fulfilment
Repo: github.com/org/order-service

HTTP Routes (Inbound):
  POST /orders - Create a new order
  GET /orders/{id} - Fetch order by ID
  PATCH /orders/{id}/cancel - Cancel an in-flight order

Kafka Listeners (Inbound):
  payment.completed - Marks order as paid and triggers fulfilment
  inventory.reserved - Confirms stock was held; advances order state

Cron Jobs:
  expire-pending-orders (0 * * * *) - Cancels orders stuck in PENDING for >24h
  sync-fulfilment-status (*/15 * * * *) - Polls fulfilment partner API

Kafka Publishes (Outbound):
  order.created → notification-service, analytics-service
  order.cancelled → inventory-service, notification-service

REST Calls (Outbound):
  inventory-service: GET /stock/{sku}, POST /reserve
  payment-service: POST /charge
```

#### `knowledge-store list-services`

List all services with optional filters.

```bash
# All services
knowledge-store list-services

# Filter by team
knowledge-store list-services --team checkout

# Filter by language
knowledge-store list-services --language Python

# Combine filters
knowledge-store list-services --team fulfillment --language Go
```

**Output:**
```
                                    Services                                    
┏━━━━━━━━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Name          ┃ Team     ┃ Language ┃ Description                        ┃
┡━━━━━━━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ order-service │ checkout │ Go       │ Manages order lifecycle from creat │
│ payment-service │ checkout │ Node.js│ Processes payments and manages    │
│ cart-service  │ checkout │ Node.js  │ Manages shopping carts and checks │
└───────────────┴──────────┴──────────┴────────────────────────────────────┘
```

---

### Graph Queries: Kafka Topics

#### `knowledge-store who-consumes <topic>`

Find all services listening to a Kafka topic.

```bash
knowledge-store who-consumes payment.completed
```

**Output:**
```
Services consuming 'payment.completed':
  • order-service
```

#### `knowledge-store who-produces <topic>`

Find which service publishes a Kafka topic.

```bash
knowledge-store who-produces order.created
```

**Output:**
```
Services producing 'order.created':
  • order-service
```

---

### Graph Queries: Dependencies

#### `knowledge-store depends-on <service>`

Show all inbound and outbound dependencies for a service.

```bash
knowledge-store depends-on payment-service
```

**Output:**
```
payment-service dependencies:

Calls:
  • order-service

Publishes to:
  • payment.completed
  • payment.failed

Listens to:
  • order.created
```

#### `knowledge-store called-by <service>`

Find which services call this service via REST.

```bash
knowledge-store called-by inventory-service
```

**Output:**
```
Services calling 'inventory-service':
  • order-service
  • cart-service
```

---

### Graph Queries: Paths & Impact

#### `knowledge-store path <from-service> <to-service>`

Find the shortest dependency path between two services.

```bash
# Is there a dependency chain from cart to payment?
knowledge-store path cart-service payment-service
```

**Output:**
```
Path from cart-service to payment-service:
cart-service → order-service → payment-service
```

#### `knowledge-store impact <service> [--depth]`

Analyze the downstream impact if a service fails (BFS traversal).

```bash
# What services are affected if order-service goes down?
knowledge-store impact order-service --depth 2
```

**Output:**
```
Downstream impact of 'order-service' (depth=2):
  • inventory-service
  • payment-service
  • notification-service
  • shipping-service
  • analytics-service
```

---

### Organization Queries

#### `knowledge-store team <team-name>`

List all services owned by a team.

```bash
knowledge-store team checkout
```

**Output:**
```
Services owned by team 'checkout':
  • cart-service
  • order-service
  • payment-service
```

---

### Visualization

#### `knowledge-store graph <service-name> [--depth]`

Generate a Mermaid diagram showing service dependencies as a visual graph.

```bash
# Visualize order-service and its direct dependencies
knowledge-store graph order-service --depth 1

# Deeper view (cascading dependencies)
knowledge-store graph order-service --depth 2
```

**Output:** Mermaid diagram (copy/paste into markdown, Mermaid Live Editor, or Confluence):
```mermaid
graph TD
    svc0["order-service"]
    svc1["inventory-service"]
    svc2["payment-service"]
    topic_3["📨 order.created"]
    svc0 -->|REST| svc1
    svc0 -->|REST| svc2
    svc0 -->|publishes| topic_3
```

**Use cases:**
- Document your architecture
- Share dependency structure with team
- Identify communication patterns
- Plan deployments

---

#### `knowledge-store cycles <service-name> [--depth]`

Detect circular dependencies around a service and visualize each cycle.

```bash
# Find all cycles around order-service
knowledge-store cycles order-service --depth 2

# Check if cart-service has circular dependencies
knowledge-store cycles cart-service --depth 2
```

**Output (when cycles exist):**
```
⚠ Found 2 cycle(s) around 'order-service':

Cycle 1: inventory-service → order-service → inventory-service

graph LR
    inventory-service["inventory-service"]
    order-service["order-service"]
    inventory-service -->|calls| order-service
    order-service -->|calls| inventory-service

Cycle 2: order-service → payment-service → order-service

graph LR
    order-service["order-service"]
    payment-service["payment-service"]
    order-service -->|calls| payment-service
    payment-service -->|calls| order-service

⚠ Circular dependencies can cause:
  • Deployment ordering issues
  • Cascading failures
  • Data consistency problems
```

**Output (no cycles):**
```
✓ No cycles detected around 'cart-service' (depth=2)
```

**Why this matters:**
- 🚨 Circular dependencies block parallel deployments
- 🔄 Hard to reason about service order
- 💥 Cascading failures are more likely
- 🔍 Early warning system for architectural issues

---

#### `knowledge-store visualize [service-name] [--depth] [--output] [--no-open]`

Generate an interactive HTML graph using Pyvis and open it in your browser. Nodes are color-coded by type and show tooltips on hover.

```bash
# Full graph (all services, topics, routes, jobs)
knowledge-store visualize

# Focused on one service and its neighbors
knowledge-store visualize order-service --depth 2

# Save to a custom path without auto-opening the browser
knowledge-store visualize order-service --output ./docs/graph.html --no-open
```

**Node colors:**
- Blue — services
- Orange — Kafka topics
- Green — HTTP routes
- Purple — cron jobs

**Edge colors:**
- Red — REST calls
- Orange — Kafka publish / consume
- Green — route ownership

**Output:** An `graph.html` file that opens in the browser with draggable, zoomable nodes. Hover over any node to see team, description, and endpoint details.

---

## Service Description Format

Create `.md` files in `data/services/` with YAML content:

```yaml
name: my-service
team: my-team
language: Go
repo: github.com/org/my-service
description: What this service does

inbound:
  http_routes:
    - method: GET
      path: /items
      auth: jwt
      description: List items
    - method: POST
      path: /items
      description: Create item

  kafka_listeners:
    - topic: payment.completed
      group: my-service-payments
      description: Update item status on payment

  cron_jobs:
    - name: cleanup-old-items
      schedule: "0 2 * * *"
      description: Delete items older than 30 days

outbound:
  kafka_publishes:
    - topic: item.created
      schema: schemas/item-created.avsc
      consumers: [notification-service, analytics-service]

  rest_calls:
    - target: payment-service
      paths:
        - POST /charge
        - GET /invoice/{id}
      criticality: critical
      contract: specs/payment.openapi.yaml
```

---

## Configuration

Environment variables (or edit `app/config.py`):

```bash
# Service description directory
export DATA_DIR=./data/services

# Vector database location
export DB_PATH=./.cache

# Embedding model path (auto-downloads if missing)
export EMBEDDING_MODEL=./models/all-MiniLM-L6-v2

# Results per search
export DEFAULT_SEARCH_LIMIT=10
```

---

## Architecture

### Components

- **Parser** (`app/parser.py`) — Reads YAML files, validates with Pydantic
- **Graph** (`app/graph.py`) — NetworkX DiGraph with services, routes, topics as nodes
- **Embedder** (`app/embedder.py`) — HuggingFace sentence-transformers for semantic search
- **Store** (`app/store.py`) — LanceDB vector database for embeddings
- **Search** (`app/search.py`) — Unified interface (graph + semantic)
- **CLI** (`app/cli.py`) — Typer CLI with 12 commands

### Tech Stack

| Layer | Technology | Why |
|-------|-----------|-----|
| Language | Python 3.11+ | Type-safe with Pydantic |
| CLI | Typer | Auto-generated help, validation |
| Graph | NetworkX | Shortest path, traversal |
| Embeddings | sentence-transformers (all-MiniLM-L6-v2) | Fast, local, 384-dim |
| Vector DB | LanceDB | Local, serverless, fast |
| Validation | Pydantic | Schema validation |
| Output | Rich | Formatted tables, colors |

---

## Examples: Real-World Scenarios

### Scenario 1: "Who should I notify when payment fails?"

```bash
$ knowledge-store search "payment failure notification"
$ knowledge-store who-consumes payment.failed
```

**Answer:** notification-service and order-service listen to payment.failed events.

---

### Scenario 2: "What's the blast radius if inventory-service goes down?"

```bash
$ knowledge-store impact inventory-service --depth 3
```

**Answer:** order-service, cart-service, shipping-service are directly affected. Notify these teams.

---

### Scenario 3: "How do I add a new service that publishes inventory changes?"

1. Create `data/services/my-service.md` with:
   ```yaml
   outbound:
     kafka_publishes:
       - topic: inventory.updated
         consumers: [order-service, analytics-service]
   ```

2. `knowledge-store index` — rebuilds the graph

3. `knowledge-store who-consumes inventory.updated` — verify consumers

---

### Scenario 4: "Which teams own the checkout experience?"

```bash
$ knowledge-store team checkout
```

**Answer:** 3 services (order, payment, cart) owned by checkout team.

---

## Development

### Running Tests (Future)

```bash
uv pip install pytest
pytest tests/
```

### Regenerating Documentation

The `spec/` directory contains:
- `requirements-0.1.0.md` — What the service does
- `design-0.1.0.md` — How it does it

These are generated via the `reverse-spec` skill. To update:

```bash
# (Skill integration would regenerate these)
```

---

## Troubleshooting

### "Model not found locally"
The embedding model auto-downloads on first run. Ensure you have internet on first `search` or `index`.

### "Service not found"
Check the exact service name with `knowledge-store list-services`.

### "No results found"
Try a broader search term, or filter by `--type` or `--team` to narrow down.

### "LanceDB error"
Delete `.cache/` and run `knowledge-store index` again to rebuild.

---

## Next Steps

- **Add more services** to `data/services/` using the YAML format
- **Integrate with CI/CD** to auto-generate service descriptions from code
- **Build an AI agent** that consumes this knowledge store to plan multi-service workflows
- **REST API** for programmatic access (currently CLI-only)

---

## License

MIT

---

## Questions?

Check `spec/requirements-0.1.0.md` and `spec/design-0.1.0.md` for detailed documentation.
