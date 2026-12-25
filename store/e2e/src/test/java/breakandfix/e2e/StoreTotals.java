package breakandfix.e2e;

import java.sql.Timestamp;
import java.time.Instant;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.jdbc.core.simple.JdbcClient;

/** Counts that show whether stock was lost or a payment is missing or wrong. */
final class StoreTotals {

    private static final Map<String, Long> PRICES = Map.of("keyboard", 4999L, "mouse", 1999L, "monitor", 17999L);

    private StoreTotals() {
    }

    /** Units on the shelf plus units set aside for orders. No order may change this sum. */
    static List<Long> unitsPerProduct() {
        return StoreDatabase.as("inventory").sql("""
                SELECT available + (SELECT coalesce(sum(quantity), 0) FROM inventory.reservations r
                                    WHERE r.sku = s.sku AND r.status = 'RESERVED')
                FROM inventory.stock s WHERE sku IN ('keyboard', 'mouse', 'monitor') ORDER BY sku
                """).query(Long.class).list();
    }

    static long pendingOrdersBefore(Instant time) {
        return StoreDatabase.as("orders")
                .sql("SELECT count(*) FROM orders.orders WHERE status = 'PENDING' AND created_at < ?")
                .param(Timestamp.from(time))
                .query(Long.class)
                .single();
    }

    /** Orders placed in this period without exactly the payment that belongs to them. */
    static List<String> ordersWithWrongPayment(Instant from, Instant to) {
        JdbcClient ordersDatabase = StoreDatabase.as("orders");
        Map<UUID, String> expected = new HashMap<>();
        ordersDatabase.sql("SELECT id, sku, quantity, status FROM orders.orders WHERE created_at BETWEEN ? AND ?")
                .params(Timestamp.from(from), Timestamp.from(to))
                .query((row, number) -> expected.put(row.getObject("id", UUID.class),
                        (row.getString("status").equals("CONFIRMED") ? "APPROVED " : "DECLINED ")
                                + PRICES.getOrDefault(row.getString("sku"), TestProduct.PRICE_CENTS) * row.getInt("quantity")))
                .list();
        Map<UUID, String> actual = new HashMap<>();
        StoreDatabase.as("payments").sql("SELECT order_id, status || ' ' || amount_cents AS charge FROM payments.payments")
                .query((row, number) -> actual.put(row.getObject("order_id", UUID.class), row.getString("charge")))
                .list();
        return expected.entrySet().stream()
                .filter(order -> !order.getValue().equals(actual.get(order.getKey())))
                .map(order -> order.getKey() + ": expected " + order.getValue() + ", got " + actual.get(order.getKey()))
                .toList();
    }
}
