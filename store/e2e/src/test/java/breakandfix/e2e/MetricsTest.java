package breakandfix.e2e;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import com.jayway.jsonpath.JsonPath;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class MetricsTest {

    private static final List<String> METRICS_OF_EVERY_SERVICE = List.of(
            "spring_kafka_listener_seconds_count{service='%s', error='none'}",
            "spring_kafka_listener_seconds_bucket{service='%s'}",
            "jdbc_query_seconds_bucket{service='%s'}",
            "hikaricp_connections_active{service='%s'}",
            "jvm_memory_used_bytes{service='%s'}",
            "outbox_waiting{service='%s'}",
            "database_sessions_waiting_for_lock{service='%s'}",
            "kafka_consumergroup_lag{consumergroup='%s'}");

    private final OrdersApi orders = new OrdersApi();

    @ParameterizedTest
    @ValueSource(strings = {"orders", "inventory", "payments"})
    void everyServiceReportsItsMetrics(String service) {
        placeOrder();

        for (String metric : METRICS_OF_EVERY_SERVICE) {
            String query = metric.formatted(service);
            await(query).atMost(MonitoringApi.FRESHNESS).untilAsserted(() -> assertThat(series(query)).isNotEmpty());
        }
    }

    @Test
    void httpRequestsAreMeasuredWithoutHealthChecks() {
        placeOrder();

        await().atMost(MonitoringApi.FRESHNESS).untilAsserted(() ->
                assertThat(series("http_server_requests_seconds_bucket{uri='/orders', status='202'}")).isNotEmpty());
        assertThat(series("http_server_requests_seconds_count{uri=~'/actuator.*'}")).isEmpty();
    }

    private void placeOrder() {
        TestProduct product = TestProduct.withStock(1);
        orders.place(UUID.randomUUID().toString(), product.sku(), 1, "test-card");
    }

    private static List<Object> series(String query) {
        return JsonPath.read(MonitoringApi.queryMetrics(query), "$.data.result");
    }
}
