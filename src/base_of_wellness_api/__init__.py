"""HTTP API для операторов и регулярные команды — точка сборки модуля `base_of_wellness`.

Читает конфигурацию, создаёт адаптеры и вызывает сценарии (ADR-0044, ADR-0046).
"""

from base_of_wellness_api.app import create_app, create_app_from_env

__all__ = ["create_app", "create_app_from_env"]
