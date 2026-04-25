name: notification-service
team: communication
language: Node.js
repo: github.com/org/notification-service
description: Sends emails, SMS, and push notifications to users

inbound:
  http_routes:
    - method: POST
      path: /notify/email
      auth: jwt
      description: Send email notification
    - method: POST
      path: /notify/sms
      auth: jwt
      description: Send SMS notification
    - method: POST
      path: /notify/push
      auth: jwt
      description: Send push notification

  kafka_listeners:
    - topic: order.created
      group: notification-service-orders
      description: Notify user of new order
    - topic: order.cancelled
      group: notification-service-cancels
      description: Notify user of order cancellation
    - topic: payment.completed
      group: notification-service-payments
      description: Notify user of successful payment
    - topic: payment.failed
      group: notification-service-payment-failures
      description: Notify user of payment failure
    - topic: auth.login
      group: notification-service-auth
      description: Send login confirmation
    - topic: user.created
      group: notification-service-users
      description: Send welcome email
    - topic: inventory.low-stock
      group: notification-service-stock
      description: Notify admin of low stock

  cron_jobs:
    - name: send-digest
      schedule: "0 8 * * *"
      description: Send daily digest to users

outbound:
  kafka_publishes:
    - topic: notification.sent
      schema: schemas/notification-sent.avsc
      consumers: [analytics-service]
