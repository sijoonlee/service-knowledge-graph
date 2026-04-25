name: inventory-service
team: fulfillment
language: Java
repo: github.com/org/inventory-service
description: Manages product inventory, stock levels, and reservations

inbound:
  http_routes:
    - method: GET
      path: /stock/{sku}
      auth: jwt
      description: Get stock level for a product
    - method: POST
      path: /reserve
      auth: jwt
      description: Reserve inventory for an order
    - method: POST
      path: /release
      auth: jwt
      description: Release reserved inventory

  kafka_listeners:
    - topic: order.created
      group: inventory-service-orders
      description: Reserve stock when order is created
    - topic: order.cancelled
      group: inventory-service-cancels
      description: Release reserved stock on cancellation

  cron_jobs:
    - name: recount-stock
      schedule: "0 3 * * 0"
      description: Weekly stock recount and audit

outbound:
  kafka_publishes:
    - topic: inventory.reserved
      schema: schemas/inventory-reserved.avsc
      consumers: [order-service]
    - topic: inventory.low-stock
      schema: schemas/inventory-low-stock.avsc
      consumers: [notification-service]

  rest_calls:
    - target: order-service
      paths:
        - GET /orders/{id}
      criticality: high
