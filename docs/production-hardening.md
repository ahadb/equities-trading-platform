# Production Hardening Checklist

Track production readiness improvements by service.

## Trade Booking Service

### Critical Issues
- [ ] Fix idempotency race condition (use INSERT ... ON CONFLICT)
- [ ] Validate data match on idempotency retry
- [ ] Add validation on `update_trade()` (book_id, symbol)
- [ ] Add validation on `cancel_trade()` (prevent cancelling filled trades)
- [ ] Add event publishing retry/outbox pattern

### Medium Priority
- [ ] Create custom exception types (TradeNotFoundError, ValidationError, etc.)
- [ ] Add optimistic locking for updates
- [ ] Add audit logging (who, what, when, why)
- [ ] Ensure idempotency check and INSERT in same transaction

### Low Priority
- [ ] Validate state transitions (can't update filled trades)
- [ ] Validate `client_trade_id` format
- [ ] Improve error messages (more specific)

## Blotter Service
- [ ] TBD

## Position/P&L Service
- [ ] TBD

## Fill Simulator
- [ ] TBD

## Market Tick Simulator
- [ ] TBD

---

## Notes
- Check off items as they're completed
- Add new items as issues are discovered
- Organize by service for easy tracking

