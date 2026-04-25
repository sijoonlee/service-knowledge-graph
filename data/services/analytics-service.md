name: analytics-service
team: data
language: Python
repo: github.com/org/analytics-service
description: Collects and aggregates analytics data from all services

inbound:
  http_routes:
    - method: GET
      path: /analytics/orders
      auth: jwt
      description: Get order analytics
    - method: GET
      path: /analytics/users
      auth: jwt
      description: Get user analytics
    - method: GET
      path: /analytics/revenue
      auth: jwt
      description: Get revenue metrics

  kafka_listeners:
    - topic: order.created
      group: analytics-service-orders
      description: Track order events
    - topic: order.cancelled
      group: analytics-service-cancels
      description: Track order cancellations
    - topic: payment.completed
      group: analytics-service-payments
      description: Track successful payments
    - topic: auth.login
      group: analytics-service-auth
      description: Track login events
    - topic: user.created
      group: analytics-service-users
      description: Track new users
    - topic: notification.sent
      group: analytics-service-notifications
      description: Track notification delivery

  cron_jobs:
    - name: aggregate-daily-metrics
      schedule: "0 1 * * *"
      description: Aggregate metrics daily
    - name: cleanup-old-events
      schedule: "0 4 * * *"
      description: Archive old analytics data

outbound:
  rest_calls: []
