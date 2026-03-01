"""Event bus interface"""

from abc import ABC, abstractmethod
from typing import Callable, Protocol

from ..events.event import BaseEvent, EventType


EventHandler = Callable[[BaseEvent], None]
"""Type alias for event handler functions"""


class EventBus(ABC):
    """Abstract interface for event bus"""

    @abstractmethod
    async def publish(self, event: BaseEvent) -> None:
        """
        Publish an event to all subscribers.

        Args:
            event: The event to publish
        """
        pass

    @abstractmethod
    def subscribe(
        self, event_type: EventType, handler: EventHandler
    ) -> str:
        """
        Subscribe to events of a specific type.

        Args:
            event_type: The type of event to subscribe to
            handler: The handler function to call when event is published

        Returns:
            Subscription ID that can be used to unsubscribe
        """
        pass

    @abstractmethod
    def unsubscribe(self, subscription_id: str) -> None:
        """
        Unsubscribe from events using subscription ID.

        Args:
            subscription_id: The subscription ID returned from subscribe()
        """
        pass

