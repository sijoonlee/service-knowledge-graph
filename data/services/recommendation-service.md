name: recommendation-service
team: product
language: Python
repo: github.com/org/recommendation-service
description: Provides product recommendations based on user behavior

inbound:
  http_routes:
    - method: POST
      path: /recommendations
      auth: jwt
      description: Get product recommendations for a user
    - method: GET
      path: /recommendations/{user_id}
      auth: jwt
      description: Get cached recommendations for user

  kafka_listeners:
    - topic: order.created
      group: recommendation-service-orders
      description: Update recommendation model with order data
    - topic: user.updated
      group: recommendation-service-users
      description: Update user preferences in recommendations

  cron_jobs:
    - name: retrain-model
      schedule: "0 4 * * 0"
      description: Weekly model retraining with new data
    - name: generate-batch-recommendations
      schedule: "0 6 * * *"
      description: Generate recommendations for all active users

outbound:
  kafka_publishes:
    - topic: recommendations.generated
      schema: schemas/recommendations-generated.avsc
      consumers: [analytics-service]

  rest_calls:
    - target: review-service
      paths:
        - GET /products/{sku}/reviews
      criticality: normal
