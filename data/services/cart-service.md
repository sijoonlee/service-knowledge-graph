name: cart-service
team: checkout
language: Node.js
repo: github.com/org/cart-service
description: Manages shopping carts and checkout workflows

inbound:
  http_routes:
    - method: GET
      path: /carts/{user_id}
      auth: jwt
      description: Get user's shopping cart
    - method: POST
      path: /carts/{user_id}/items
      auth: jwt
      description: Add item to cart
    - method: DELETE
      path: /carts/{user_id}/items/{item_id}
      auth: jwt
      description: Remove item from cart
    - method: POST
      path: /carts/{user_id}/checkout
      auth: jwt
      description: Initiate checkout

  cron_jobs:
    - name: cleanup-abandoned-carts
      schedule: "0 2 * * *"
      description: Remove abandoned carts after 7 days

outbound:
  kafka_publishes:
    - topic: cart.abandoned
      schema: schemas/cart-abandoned.avsc
      consumers: [notification-service, analytics-service]

  rest_calls:
    - target: inventory-service
      paths:
        - GET /stock/{sku}
      criticality: high
    - target: recommendation-service
      paths:
        - POST /recommendations
      criticality: normal
