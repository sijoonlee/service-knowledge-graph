name: user-service
team: platform
language: Python
repo: github.com/org/user-service
description: Manages user profiles, preferences, and account information

inbound:
  http_routes:
    - method: GET
      path: /users/{id}
      auth: jwt
      description: Fetch user profile by ID
    - method: POST
      path: /users
      description: Create new user account
    - method: PATCH
      path: /users/{id}
      auth: jwt
      description: Update user profile
    - method: GET
      path: /users/{id}/preferences
      auth: jwt
      description: Get user preferences

  kafka_listeners:
    - topic: auth.login
      group: user-service-auth
      description: Track user login events
    - topic: order.completed
      group: user-service-orders
      description: Update user order history

outbound:
  kafka_publishes:
    - topic: user.created
      schema: schemas/user-created.avsc
      consumers: [notification-service, analytics-service]
    - topic: user.updated
      schema: schemas/user-updated.avsc
      consumers: [analytics-service]

  rest_calls:
    - target: notification-service
      paths:
        - POST /notify/email
      criticality: high
