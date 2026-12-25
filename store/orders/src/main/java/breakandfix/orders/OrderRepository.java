package breakandfix.orders;

import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;

@Repository
class OrderRepository {

    private static final String SELECT_ORDER =
            "SELECT id, sku, quantity, payment_method, status, rejection_reason FROM orders ";

    private final JdbcClient jdbc;

    OrderRepository(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    /** Returns false when an order with this idempotency key already exists. */
    boolean insertPending(UUID id, String idempotencyKey, OrderRequest request) {
        return jdbc.sql("""
                        INSERT INTO orders (id, idempotency_key, sku, quantity, payment_method, status)
                        VALUES (?, ?, ?, ?, ?, 'PENDING')
                        ON CONFLICT (idempotency_key) DO NOTHING
                        """)
                .params(id, idempotencyKey, request.sku(), request.quantity(), request.paymentMethod())
                .update() == 1;
    }

    Optional<Order> findById(UUID id) {
        return jdbc.sql(SELECT_ORDER + "WHERE id = ?").param(id).query(Order.class).optional();
    }

    Order getByIdempotencyKey(String idempotencyKey) {
        return jdbc.sql(SELECT_ORDER + "WHERE idempotency_key = ?")
                .param(idempotencyKey)
                .query(Order.class)
                .single();
    }

    /** Returns false when the order is not PENDING, which happens when a message is delivered twice. */
    boolean confirm(UUID id) {
        return jdbc.sql("UPDATE orders SET status = 'CONFIRMED' WHERE id = ? AND status = 'PENDING'")
                .param(id)
                .update() == 1;
    }

    /** Returns false when the order is not PENDING, which happens when a message is delivered twice. */
    boolean reject(UUID id, String reason) {
        return jdbc.sql("""
                        UPDATE orders SET status = 'REJECTED', rejection_reason = ?
                        WHERE id = ? AND status = 'PENDING'
                        """)
                .params(reason, id)
                .update() == 1;
    }
}
