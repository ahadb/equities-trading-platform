"""In-memory event bus implementation"""

import asyncio
from collections import defaultdict
from typing import Callable, Dict, List
from uuid import uuid4

from ..events.event import BaseEvent, EventType
from ..interfaces.event_bus import EventBus, EventHandler
from ..logging_config import get_logger

logger = get_logger(__name__)


class InMemoryEventBus(EventBus):
    """
    In-memory event bus implementation using async pub/sub.

    Supports multiple subscribers per event type.
    Handles subscriber failures gracefully (logs errors, continues processing).
    """

    def __init__(self):
        """Initialize the event bus"""
        # Map of event_type -> list of (subscription_id, handler) tuples
        self._subscribers: Dict[EventType, List[tuple[str, EventHandler]]] = (
            defaultdict(list)
        )
        # Map of subscription_id -> (event_type, handler) for quick unsubscribe
        self._subscriptions: Dict[str, tuple[EventType, EventHandler]] = {}
        self._lock = asyncio.Lock()

    async def publish(self, event: BaseEvent) -> None:
        """
        Publish an event to all subscribers of its type.

        Args:
            event: The event to publish
        """
        event_type = event.type
        handlers = self._subscribers.get(event_type, [])

        if not handlers:
            logger.debug(f"No subscribers for event type {event_type}")
            return

        logger.debug(
            f"Publishing {event_type} to {len(handlers)} subscriber(s)"
        )

        # Call all handlers, handling errors gracefully
        for subscription_id, handler in handlers:
            try:
                # Support both sync and async handlers
                if asyncio.iscoroutinefunction(handler):
                    await handler(event)
                else:
                    handler(event)
            except Exception as e:
                logger.error(
                    f"Error in handler {subscription_id} for event {event_type}: {e}",
                    exc_info=True,
                )
                # Continue processing other handlers even if one fails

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
        subscription_id = str(uuid4())

        # Add to subscribers list
        self._subscribers[event_type].append((subscription_id, handler))
        # Add to subscriptions map for quick lookup
        self._subscriptions[subscription_id] = (event_type, handler)

        logger.debug(
            f"Subscribed {subscription_id} to event type {event_type}"
        )

        return subscription_id

    def unsubscribe(self, subscription_id: str) -> None:
        """
        Unsubscribe from events using subscription ID.

        Args:
            subscription_id: The subscription ID returned from subscribe()
        """
        if subscription_id not in self._subscriptions:
            logger.warning(
                f"Attempted to unsubscribe unknown subscription: {subscription_id}"
            )
            return

        event_type, handler = self._subscriptions[subscription_id]

        # Remove from subscribers list
        subscribers = self._subscribers[event_type]
        subscribers[:] = [
            (sub_id, h) for sub_id, h in subscribers if sub_id != subscription_id
        ]

        # If no more subscribers for this event type, remove the key
        if not subscribers:
            del self._subscribers[event_type]

        # Remove from subscriptions map
        del self._subscriptions[subscription_id]

        logger.debug(
            f"Unsubscribed {subscription_id} from event type {event_type}"
        )

    def get_subscriber_count(self, event_type: EventType) -> int:
        """
        Get the number of subscribers for an event type.

        Args:
            event_type: The event type to check

        Returns:
            Number of subscribers
        """
        return len(self._subscribers.get(event_type, []))

