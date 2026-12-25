package breakandfix.e2e;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Isolated;

@Isolated("Stops the monitoring containers, which other tests read from")
class MonitoringOutageTest {

    private final OrdersApi orders = new OrdersApi();

    @AfterEach
    void startMonitoring() throws Exception {
        Compose.run("up", "--detach", "--wait", "--no-recreate",
                "loki", "tempo", "prometheus", "kafka-exporter", "grafana");
    }

    @Test
    void orderIsConfirmedWhileMonitoringIsStopped() throws Exception {
        TestProduct product = TestProduct.withStock(10);
        Compose.run("stop", "loki", "tempo", "prometheus", "kafka-exporter", "grafana");

        UUID orderId = orders.place(UUID.randomUUID().toString(), product.sku(), 3, "test-card").orderId();

        await().atMost(Duration.ofSeconds(20)).untilAsserted(() ->
                assertThat(orders.get(orderId).orderStatus()).isEqualTo("CONFIRMED"));
        assertThat(product.available()).isEqualTo(7);
    }
}
