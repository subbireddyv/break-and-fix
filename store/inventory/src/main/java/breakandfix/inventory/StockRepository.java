package breakandfix.inventory;

import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;

@Repository
class StockRepository {

    record Reservation(String sku, int quantity) {
    }

    private final JdbcClient jdbc;

    StockRepository(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    Optional<StockLevel> find(String sku) {
        return jdbc.sql("SELECT sku, available, unit_price_cents FROM stock WHERE sku = ?")
                .param(sku)
                .query(StockLevel.class)
                .optional();
    }

    /** Returns the unit price, or empty when the product is unknown or there is not enough stock. */
    Optional<Long> take(String sku, int quantity) {
        return jdbc.sql("""
                        UPDATE stock SET available = available - ?
                        WHERE sku = ? AND available >= ?
                        RETURNING unit_price_cents
                        """)
                .params(quantity, sku, quantity)
                .query(Long.class)
                .optional();
    }

    void putBack(String sku, int quantity) {
        jdbc.sql("UPDATE stock SET available = available + ? WHERE sku = ?").params(quantity, sku).update();
    }

    /** Returns false when this order was already handled, which happens when a message is delivered twice. */
    boolean insertReservation(UUID orderId, String sku, int quantity) {
        return jdbc.sql("""
                        INSERT INTO reservations (order_id, sku, quantity, status) VALUES (?, ?, ?, 'RESERVED')
                        ON CONFLICT (order_id) DO NOTHING
                        """)
                .params(orderId, sku, quantity)
                .update() == 1;
    }

    void markRejected(UUID orderId) {
        jdbc.sql("UPDATE reservations SET status = 'REJECTED' WHERE order_id = ?").param(orderId).update();
    }

    /** Returns empty when the order holds no stock, which happens when a message is delivered twice. */
    Optional<Reservation> markReleased(UUID orderId) {
        return jdbc.sql("""
                        UPDATE reservations SET status = 'RELEASED'
                        WHERE order_id = ? AND status = 'RESERVED'
                        RETURNING sku, quantity
                        """)
                .param(orderId)
                .query(Reservation.class)
                .optional();
    }
}
