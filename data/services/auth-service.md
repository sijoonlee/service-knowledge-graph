name: auth-service
team: platform
language: Go
repo: github.com/org/auth-service
description: Handles user authentication and JWT token generation for all services

inbound:
  http_routes:
    - method: POST
      path: /auth/login
      description: Authenticate user and return JWT token
    - method: POST
      path: /auth/refresh
      description: Refresh expired JWT token
    - method: GET
      path: /auth/validate
      auth: jwt
      description: Validate JWT token and return user info
    - method: POST
      path: /auth/logout
      auth: jwt
      description: Revoke JWT token

  cron_jobs:
    - name: cleanup-expired-tokens
      schedule: "0 * * * *"
      description: Remove expired tokens from cache

outbound:
  kafka_publishes:
    - topic: auth.login
      schema: schemas/auth-login.avsc
      consumers: [analytics-service, notification-service]
    - topic: auth.logout
      schema: schemas/auth-logout.avsc
      consumers: [analytics-service]

  rest_calls:
    - target: user-service
      paths:
        - GET /users/{id}
        - POST /users/{id}/verify
      criticality: critical
