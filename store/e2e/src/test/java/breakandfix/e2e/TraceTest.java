package breakandfix.e2e;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class TraceTest {

    private final OrdersApi orders = new OrdersApi();
    private final TestTrace trace = TestTrace.create();

    @Test
    void confirmedOrderIsOneTraceAcrossAllServices() {
        assertOrderHasOneTrace("test-card", TestTrace.CONFIRMED_ORDER);
    }

    @Test
    void declinedOrderIsOneTraceAcrossAllServices() {
        assertOrderHasOneTrace("test-card-declined", TestTrace.DECLINED_ORDER);
    }

    @Test
    void recentOrderIsFoundBySearch() {
        Instant start = Instant.now().minusSeconds(1);
        TestProduct product = TestProduct.withStock(1);
        orders.place(UUID.randomUUID().toString(), product.sku(), 1, "test-card", trace);

        // Tempo leaves out leading zeros in the ids that a search returns.
        String shownId = trace.traceId().replaceFirst("^0+", "");
        await().atMost(MonitoringApi.FRESHNESS).untilAsserted(() -> assertThat(MonitoringApi.searchTracesSince(
                "{resource.service.name=\"orders\" && name=\"http post /orders\"}", start)).contains(shownId));
    }

    private void assertOrderHasOneTrace(String paymentMethod, List<String> expectedSteps) {
        TestProduct product = TestProduct.withStock(1);
        orders.place(UUID.randomUUID().toString(), product.sku(), 1, paymentMethod, trace);

        await().atMost(MonitoringApi.FRESHNESS).ignoreExceptions()
                .untilAsserted(() -> trace.assertComplete(expectedSteps));
    }
}
