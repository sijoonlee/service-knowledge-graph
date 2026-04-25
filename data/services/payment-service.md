name: payment-service
team: checkout
language: Node.js
repo: github.com/org/payment-service
description: Processes payments and manages payment methods for orders

inbound:
  http_routes:
    - method: POST
      path: /payments
      auth: jwt
      description: Process payment for an order
    - method: GET
      path: /payments/{id}
      auth: jwt
      description: Fetch payment status
    - method: POST
      path: /payments/{id}/refund
      auth: jwt
      description: Refund a payment

  kafka_listeners:
    - topic: order.created
      group: payment-service-orders
      description: Initiate payment for new orders

  cron_jobs:
    - name: reconcile-payments
      schedule: "0 2 * * *"
      description: Reconcile payments with gateway

outbound:
  kafka_publishes:
    - topic: payment.completed
      schema: schemas/payment-completed.avsc
      consumers: [order-service, notification-service, analytics-service]
    - topic: payment.failed
      schema: schemas/payment-failed.avsc
      consumers: [order-service, notification-service]

  rest_calls:
    - target: order-service
      paths:
        - GET /orders/{id}
        - PATCH /orders/{id}/payment-status
      criticality: critical
