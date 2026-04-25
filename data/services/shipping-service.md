name: shipping-service
team: fulfillment
language: Go
repo: github.com/org/shipping-service
description: Manages shipping, tracking, and delivery of orders

inbound:
  http_routes:
    - method: POST
      path: /shipments
      auth: jwt
      description: Create a shipment
    - method: GET
      path: /shipments/{id}
      auth: jwt
      description: Get shipment status
    - method: PATCH
      path: /shipments/{id}/cancel
      auth: jwt
      description: Cancel a shipment

  kafka_listeners:
    - topic: order.completed
      group: shipping-service-orders
      description: Create shipment for completed order

  cron_jobs:
    - name: sync-tracking
      schedule: "*/30 * * * *"
      description: Sync tracking info from carriers

outbound:
  kafka_publishes:
    - topic: shipment.created
      schema: schemas/shipment-created.avsc
      consumers: [notification-service, analytics-service]
    - topic: shipment.delivered
      schema: schemas/shipment-delivered.avsc
      consumers: [order-service, notification-service]

  rest_calls:
    - target: order-service
      paths:
        - GET /orders/{id}
        - PATCH /orders/{id}/shipping-status
      criticality: high
