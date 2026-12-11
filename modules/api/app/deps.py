"""Bağımlılık enjeksiyonu: router'lar depoları ve MQTT köprüsünü buradan alır.
Testlerde app.state'e sahte (fake) nesneler konur, kod değişmez."""
from dataclasses import dataclass

from fastapi import Request


@dataclass
class Repos:
    rules: object
    events: object
    zones: object
    history: object
    harvests: object


def get_repos(request: Request) -> Repos:
    return request.app.state.repos


def get_bus(request: Request):
    return request.app.state.bus
