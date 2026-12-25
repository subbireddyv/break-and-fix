package breakandfix.e2e;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import com.jayway.jsonpath.JsonPath;
import java.time.Duration;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Isolated;

@Isolated("Stops inventory, which other tests need")
class ConsumerLagTest {

    private final OrdersApi orders = new OrdersApi();

    @AfterEach
    void startInventory() throws Exception {
        Compose.run("up", "--detach", "--wait", "--no-recreate", "inventory");
    }

    @Test
    void waitingKafkaMessagesAreCountedWhileTheirReaderIsStopped() throws Exception {
        TestProduct product = TestProduct.withStock(1);
        Compose.run("stop", "inventory");

        UUID orderId = orders.place(UUID.randomUUID().toString(), product.sku(), 1, "test-card").orderId();

        await().atMost(MonitoringApi.FRESHNESS).untilAsserted(() -> assertThat(waitingFor("inventory")).isEqualTo(1));
        startInventory();
        await().atMost(Duration.ofSeconds(60)).untilAsserted(() ->
                assertThat(orders.get(orderId).orderStatus()).isEqualTo("CONFIRMED"));
    }

    private static int waitingFor(String service) {
        String response = MonitoringApi.queryMetrics("sum(kafka_consumergroup_lag{consumergroup='" + service + "'})");
        List<String> values = JsonPath.read(response, "$.data.result[*].value[1]");
        return Integer.parseInt(values.getFirst());
    }
}
