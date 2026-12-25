package breakandfix.payments;

import java.util.UUID;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;

@Repository
class PaymentRepository {

    private final JdbcClient jdbc;

    PaymentRepository(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    /** Returns false when this order was already charged, which happens when a message is delivered twice. */
    boolean insert(UUID orderId, long amountCents, boolean approved) {
        return jdbc.sql("""
                        INSERT INTO payments (order_id, amount_cents, status) VALUES (?, ?, ?)
                        ON CONFLICT (order_id) DO NOTHING
                        """)
                .params(orderId, amountCents, approved ? "APPROVED" : "DECLINED")
                .update() == 1;
    }
}
