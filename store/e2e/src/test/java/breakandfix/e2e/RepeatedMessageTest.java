package breakandfix.e2e;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;

/**
 * Each test sends one message twice and then a message for a second order. Messages are handled in order, so once
 * the second order has a result, both copies of the first message have been handled too.
 */
class RepeatedMessageTest {

    private final UUID order = UUID.randomUUID();
    private final UUID nextOrder = UUID.randomUUID();
    private final TestProduct product = TestProduct.withStock(10);

    @Test
    void stockIsReservedOnce() {
        StoreKafka.send("order-placed", order, orderPlaced(order, 3));
        StoreKafka.send("order-placed", order, orderPlaced(order, 3));
        StoreKafka.send("order-placed", nextOrder, orderPlaced(nextOrder, 1));

        assertThat(StoreKafka.orderIdsUpTo("stock-reserved", nextOrder)).containsOnlyOnce(order);
        assertThat(product.available()).isEqualTo(10 - 3 - 1);
    }

    @Test
    void stockIsReleasedOnce() {
        StoreKafka.send("order-placed", order, orderPlaced(order, 3));
        StoreKafka.send("order-placed", nextOrder, orderPlaced(nextOrder, 1));
        StoreKafka.orderIdsUpTo("stock-reserved", nextOrder);

        StoreKafka.send("payment-declined", order, paymentDeclined(order));
        StoreKafka.send("payment-declined", order, paymentDeclined(order));
        StoreKafka.send("payment-declined", nextOrder, paymentDeclined(nextOrder));

        assertThat(StoreKafka.orderIdsUpTo("stock-released", nextOrder)).containsOnlyOnce(order);
        assertThat(product.available()).isEqualTo(10);
    }

    @Test
    void paymentIsChargedOnce() {
        StoreKafka.send("stock-reserved", order, stockReserved(order));
        StoreKafka.send("stock-reserved", order, stockReserved(order));
        StoreKafka.send("stock-reserved", nextOrder, stockReserved(nextOrder));

        assertThat(StoreKafka.orderIdsUpTo("payment-approved", nextOrder)).containsOnlyOnce(order);
        assertThat(StoreDatabase.as("payments")
                .sql("SELECT amount_cents FROM payments.payments WHERE order_id = ?")
                .param(order)
                .query(Long.class)
                .list()).containsExactly(3000L);
    }

    private String orderPlaced(UUID orderId, int quantity) {
        return """
                {"orderId": "%s", "sku": "%s", "quantity": %d, "paymentMethod": "test-card"}
                """.formatted(orderId, product.sku(), quantity);
    }

    private static String stockReserved(UUID orderId) {
        return """
                {"orderId": "%s", "amountCents": 3000, "paymentMethod": "test-card"}
                """.formatted(orderId);
    }

    private static String paymentDeclined(UUID orderId) {
        return """
                {"orderId": "%s", "reason": "PAYMENT_DECLINED"}
                """.formatted(orderId);
    }
}
