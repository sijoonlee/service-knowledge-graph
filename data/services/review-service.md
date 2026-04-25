name: review-service
team: product
language: Python
repo: github.com/org/review-service
description: Manages product reviews and ratings

inbound:
  http_routes:
    - method: GET
      path: /products/{sku}/reviews
      description: Get reviews for a product
    - method: POST
      path: /products/{sku}/reviews
      auth: jwt
      description: Submit a product review
    - method: GET
      path: /reviews/{id}
      description: Get review details
    - method: DELETE
      path: /reviews/{id}
      auth: jwt
      description: Delete a review

  kafka_listeners:
    - topic: order.completed
      group: review-service-orders
      description: Prompt user to review purchased items

  cron_jobs:
    - name: moderate-reviews
      schedule: "0 10 * * *"
      description: Review and moderate new submissions

outbound:
  kafka_publishes:
    - topic: review.submitted
      schema: schemas/review-submitted.avsc
      consumers: [notification-service, analytics-service]

  rest_calls:
    - target: user-service
      paths:
        - GET /users/{id}
      criticality: normal
