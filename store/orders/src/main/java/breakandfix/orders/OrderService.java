package breakandfix.orders;

import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderService {

    record OrderPlaced(UUID orderId, String sku, int quantity, String paymentMethod) {
    }

    record Placement(Order order, boolean created) {
    }

    private static final Logger log = LoggerFactory.getLogger(OrderService.class);

    private final OrderRepository orders;
    private final Outbox outbox;

    OrderService(OrderRepository orders, Outbox outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public Placement place(String idempotencyKey, OrderRequest request) {
        UUID id = UUID.randomUUID();
        boolean created = orders.insertPending(id, idempotencyKey, request);
        Order order = orders.getByIdempotencyKey(idempotencyKey);
        if (created) {
            outbox.add("order-placed", id,
                    new OrderPlaced(id, request.sku(), request.quantity(), request.paymentMethod()));
            log.info("Order {} placed: {} x {}", id, request.quantity(), request.sku());
        } else if (!request.matches(order)) {
            throw new IdempotencyKeyReusedException();
        }
        return new Placement(order, created);
    }

    @Transactional
    public void confirm(UUID orderId) {
        if (orders.confirm(orderId)) {
            log.info("Order {} confirmed", orderId);
        }
    }

    @Transactional
    public void reject(UUID orderId, String reason) {
        if (orders.reject(orderId, reason)) {
            log.info("Order {} rejected: {}", orderId, reason);
        }
    }
}
