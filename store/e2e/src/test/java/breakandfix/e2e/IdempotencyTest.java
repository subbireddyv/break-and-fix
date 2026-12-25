package breakandfix.e2e;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;

class IdempotencyTest {

    private final OrdersApi orders = new OrdersApi();
    private final String key = UUID.randomUUID().toString();
    private final String sku = "test-" + UUID.randomUUID();

    @Test
    void sameRequestTwiceCreatesOneOrder() {
        OrdersApi.Response first = orders.place(key, sku, 1, "test-card");
        OrdersApi.Response second = orders.place(key, sku, 1, "test-card");

        assertThat(first.status()).isEqualTo(202);
        assertThat(second.status()).isEqualTo(200);
        assertThat(second.orderId()).isEqualTo(first.orderId());
        assertThat(savedOrders()).isEqualTo(1);
    }

    @Test
    void sameRequestSentAtTheSameTimeCreatesOneOrder() throws Exception {
        Callable<OrdersApi.Response> place = () -> orders.place(key, sku, 1, "test-card");

        try (var executor = Executors.newFixedThreadPool(8)) {
            List<Future<OrdersApi.Response>> responses =
                    executor.invokeAll(Stream.generate(() -> place).limit(8).toList());

            UUID orderId = responses.getFirst().get().orderId();
            for (Future<OrdersApi.Response> response : responses) {
                assertThat(response.get().orderId()).isEqualTo(orderId);
            }
        }
        assertThat(savedOrders()).isEqualTo(1);
    }

    @Test
    void sameKeyWithDifferentContentsIsRefused() {
        orders.place(key, sku, 1, "test-card");

        assertThat(orders.place(key, sku, 2, "test-card").status()).isEqualTo(409);
        assertThat(savedOrders()).isEqualTo(1);
    }

    private long savedOrders() {
        return StoreDatabase.as("orders").sql("SELECT count(*) FROM orders.orders WHERE sku = ?")
                .param(sku)
                .query(Long.class)
                .single();
    }
}
