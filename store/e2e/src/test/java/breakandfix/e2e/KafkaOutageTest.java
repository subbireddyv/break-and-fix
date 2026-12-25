package breakandfix.e2e;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Isolated;

@Isolated("Stops Kafka, which every other test needs")
class KafkaOutageTest {

    private final OrdersApi orders = new OrdersApi();

    @AfterEach
    void startKafka() throws Exception {
        Compose.run("up", "--detach", "--wait", "--no-recreate", "kafka", "orders");
    }

    @Test
    void orderPlacedWhileKafkaIsDownIsCompletedLater() throws Exception {
        TestProduct product = TestProduct.withStock(10);
        TestTrace trace = TestTrace.create();
        Compose.run("stop", "kafka");

        OrdersApi.Response placed = orders.place(
                UUID.randomUUID().toString(), product.sku(), 3, "test-card", trace);
        assertThat(placed.status()).isEqualTo(202);
        await().atMost(MonitoringApi.FRESHNESS).untilAsserted(() ->
                assertThat(MonitoringApi.queryMetrics("outbox_waiting{service='orders'} > 0")).contains("outbox_waiting"));

        // A restart shows that the waiting message is in the database and not only in the service's memory.
        Compose.run("restart", "--no-deps", "orders");
        assertThat(waitingMessages(placed.orderId())).isEqualTo(1);

        startKafka();

        await().atMost(Duration.ofSeconds(60)).ignoreExceptions().untilAsserted(() ->
                assertThat(orders.get(placed.orderId()).orderStatus()).isEqualTo("CONFIRMED"));
        assertThat(waitingMessages(placed.orderId())).isZero();
        assertThat(product.available()).isEqualTo(7);
        await().atMost(MonitoringApi.FRESHNESS).untilAsserted(() -> trace.assertComplete(TestTrace.CONFIRMED_ORDER));
        StoreLogs.mentioning(placed.orderId()).assertAllHaveTraceId(trace.traceId());
    }

    private static long waitingMessages(UUID orderId) {
        return StoreDatabase.as("orders").sql("SELECT count(*) FROM orders.outbox WHERE message_key = ?")
                .param(orderId.toString())
                .query(Long.class)
                .single();
    }
}
