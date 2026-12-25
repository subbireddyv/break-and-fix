package breakandfix.e2e;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Isolated;

@Isolated("Hides the payments table, which other tests need")
class RetryTest {

    private final OrdersApi orders = new OrdersApi();

    @AfterEach
    void showPaymentsTable() {
        StoreDatabase.as("payments").sql("ALTER TABLE IF EXISTS payments.payments_hidden RENAME TO payments").update();
    }

    @Test
    void failedMessageIsLoggedCountedAndRetriedUntilItSucceeds() {
        TestTrace trace = TestTrace.create();
        TestProduct product = TestProduct.withStock(1);
        StoreDatabase.as("payments").sql("ALTER TABLE payments.payments RENAME TO payments_hidden").update();

        UUID orderId = orders.place(
                UUID.randomUUID().toString(), product.sku(), 1, "test-card", trace).orderId();

        await().atMost(MonitoringApi.FRESHNESS).untilAsserted(() -> {
            StoreLogs logs = StoreLogs.mentioning(orderId);
            assertThat(logs.lines()).anySatisfy(line ->
                    assertThat(line).contains("to handle stock-reserved", "relation \"payments\" does not exist"));
            logs.assertAllHaveTraceId(trace.traceId());
            assertThat(MonitoringApi.queryMetrics("spring_kafka_listener_seconds_count{service='payments', error!='none'}"))
                    .contains("stock-reserved");
        });

        showPaymentsTable();
        await().atMost(Duration.ofSeconds(20)).untilAsserted(() ->
                assertThat(orders.get(orderId).orderStatus()).isEqualTo("CONFIRMED"));
    }
}
