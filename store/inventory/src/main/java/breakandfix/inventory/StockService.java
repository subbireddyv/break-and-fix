package breakandfix.inventory;

import java.util.Optional;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class StockService {

    record StockReserved(UUID orderId, long amountCents, String paymentMethod) {
    }

    record StockRejected(UUID orderId, String reason) {
    }

    record StockReleased(UUID orderId, String reason) {
    }

    private static final Logger log = LoggerFactory.getLogger(StockService.class);

    private final StockRepository stock;
    private final Outbox outbox;

    StockService(StockRepository stock, Outbox outbox) {
        this.stock = stock;
        this.outbox = outbox;
    }

    @Transactional
    public void reserve(UUID orderId, String sku, int quantity, String paymentMethod) {
        if (!stock.insertReservation(orderId, sku, quantity)) {
            log.info("Order {} already has a reservation decision, ignoring repeated message", orderId);
            return;
        }
        Optional<Long> unitPriceCents = stock.take(sku, quantity);
        if (unitPriceCents.isEmpty()) {
            stock.markRejected(orderId);
            outbox.add("stock-rejected", orderId, new StockRejected(orderId, "OUT_OF_STOCK"));
            log.info("Not enough {} for order {}", sku, orderId);
            return;
        }
        outbox.add("stock-reserved", orderId,
                new StockReserved(orderId, unitPriceCents.get() * quantity, paymentMethod));
        log.info("Reserved {} x {} for order {}", quantity, sku, orderId);
    }

    @Transactional
    public void release(UUID orderId, String reason) {
        Optional<StockRepository.Reservation> released = stock.markReleased(orderId);
        if (released.isEmpty()) {
            log.info("Order {} holds no stock, ignoring repeated message", orderId);
            return;
        }
        stock.putBack(released.get().sku(), released.get().quantity());
        outbox.add("stock-released", orderId, new StockReleased(orderId, reason));
        log.info("Released {} x {} from order {}", released.get().quantity(), released.get().sku(), orderId);
    }
}
