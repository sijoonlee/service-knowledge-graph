from typing import Optional
from pydantic import BaseModel, Field


class HttpRoute(BaseModel):
    method: str
    path: str
    auth: Optional[str] = None
    description: str


class KafkaListener(BaseModel):
    topic: str
    group: str
    description: str


class CronJob(BaseModel):
    name: str
    schedule: str
    description: str


class InboundConfig(BaseModel):
    http_routes: list[HttpRoute] = Field(default_factory=list)
    kafka_listeners: list[KafkaListener] = Field(default_factory=list)
    cron_jobs: list[CronJob] = Field(default_factory=list)


class KafkaPublish(BaseModel):
    topic: str
    schema_file: Optional[str] = Field(None, alias="schema")
    consumers: list[str] = Field(default_factory=list)

    class Config:
        populate_by_name = True


class RestCall(BaseModel):
    target: str
    paths: list[str]
    criticality: Optional[str] = None
    contract: Optional[str] = None


class OutboundConfig(BaseModel):
    kafka_publishes: list[KafkaPublish] = Field(default_factory=list)
    rest_calls: list[RestCall] = Field(default_factory=list)


class ServiceSpec(BaseModel):
    name: str
    team: str
    language: str
    repo: str
    description: str
    inbound: InboundConfig = Field(default_factory=InboundConfig)
    outbound: OutboundConfig = Field(default_factory=OutboundConfig)
    source_file: Optional[str] = None
