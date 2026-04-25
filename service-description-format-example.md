name: order-service
team: checkout
language: Go
repo: github.com/org/order-service
description: Manages order lifecycle from creation to fulfilment

inbound:
  http_routes:
    - method: POST
      path: /orders
      auth: jwt
      description: Create a new order
    - method: GET
      path: /orders/{id}
      auth: jwt
      description: Fetch order by ID
    - method: PATCH
      path: /orders/{id}/cancel
      auth: jwt
      description: Cancel an in-flight order

  kafka_listeners:
    - topic: payment.completed
      group: order-service-payments
      description: Marks order as paid and triggers fulfilment
    - topic: inventory.reserved
      group: order-service-inventory
      description: Confirms stock was held; advances order state

  cron_jobs:
    - name: expire-pending-orders
      schedule: "0 * * * *"
      description: Cancels orders stuck in PENDING for >24h
    - name: sync-fulfilment-status
      schedule: "*/15 * * * *"
      description: Polls fulfilment partner API and updates statuses

outbound:
  kafka_publishes:
    - topic: order.created
      schema: schemas/order-created.avsc
      consumers: [notification-service, analytics-service]
    - topic: order.cancelled
      schema: schemas/order-cancelled.avsc
      consumers: [inventory-service, notification-service]

  rest_calls:
    - target: inventory-service
      paths:
        - GET /stock/{sku}
        - POST /reserve
      criticality: high
      contract: specs/inventory.openapi.yaml
    - target: payment-service
      paths:
        - POST /charge
      criticality: critical
      contract: specs/payment.openapi.yaml