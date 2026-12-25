package breakandfix.e2e;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import com.jayway.jsonpath.JsonPath;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class LogTest {

    private final OrdersApi orders = new OrdersApi();
    private final TestTrace trace = TestTrace.create();

    @Test
    void logsOfAnOrderAreFoundByTraceIdInAllServices() {
        UUID orderId = placeOrder();

        await().atMost(MonitoringApi.FRESHNESS).untilAsserted(() -> {
            StoreLogs logs = StoreLogs.withTraceId(trace.traceId());
            assertThat(logs.services()).contains("orders", "inventory", "payments");
            assertThat(logs.lines()).contains("Order " + orderId + " confirmed");
        });
    }

    @Test
    void everyLogLineAboutAnOrderHasItsTraceId() {
        UUID orderId = placeOrder();

        await().atMost(MonitoringApi.FRESHNESS).untilAsserted(() -> {
            StoreLogs logs = StoreLogs.mentioning(orderId);
            assertThat(logs.lines()).contains("Order " + orderId + " confirmed");
            logs.assertAllHaveTraceId(trace.traceId());
        });
    }

    @Test
    void orderIdsAndTraceIdsAreNotLabels() {
        UUID orderId = placeOrder();
        await().atMost(MonitoringApi.FRESHNESS).untilAsserted(() ->
                assertThat(StoreLogs.mentioning(orderId).lines()).contains("Order " + orderId + " confirmed"));

        List<String> logLabels = JsonPath.read(MonitoringApi.logLabels(), "$.data[*]");
        assertThat(logLabels).containsExactly("service_name");
        assertThat(MonitoringApi.queryMetrics("{__name__=~\".+\"}"))
                .contains("outbox_waiting")
                .doesNotContain(orderId.toString(), trace.traceId());
    }

    private UUID placeOrder() {
        TestProduct product = TestProduct.withStock(1);
        return orders.place(UUID.randomUUID().toString(), product.sku(), 1, "test-card", trace).orderId();
    }
}
