package breakandfix.e2e;

import static org.awaitility.Awaitility.await;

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

    private void assertOrderHasOneTrace(String paymentMethod, List<String> expectedSteps) {
        TestProduct product = TestProduct.withStock(1);
        orders.place(UUID.randomUUID().toString(), product.sku(), 1, paymentMethod, trace);

        await().atMost(MonitoringApi.FRESHNESS).ignoreExceptions()
                .untilAsserted(() -> trace.assertComplete(expectedSteps));
    }
}
