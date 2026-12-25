package breakandfix.e2e;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.io.IOException;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Isolated;

@Isolated("Stops Kafka, which every other test needs")
class KafkaOutageTest {

    private final OrdersApi orders = new OrdersApi();

    @AfterEach
    void startKafka() throws Exception {
        compose("up", "--detach", "--wait", "--no-recreate", "kafka", "orders");
    }

    @Test
    void orderPlacedWhileKafkaIsDownIsCompletedLater() throws Exception {
        TestProduct product = TestProduct.withStock(10);
        compose("stop", "kafka");

        OrdersApi.Response placed = orders.place(UUID.randomUUID().toString(), product.sku(), 3, "test-card");
        assertThat(placed.status()).isEqualTo(202);

        // A restart shows that the waiting message is in the database and not only in the service's memory.
        compose("restart", "--no-deps", "orders");
        assertThat(waitingMessages(placed.orderId())).isEqualTo(1);

        startKafka();

        await().atMost(Duration.ofSeconds(60)).ignoreExceptions().untilAsserted(() ->
                assertThat(orders.get(placed.orderId()).orderStatus()).isEqualTo("CONFIRMED"));
        assertThat(waitingMessages(placed.orderId())).isZero();
        assertThat(product.available()).isEqualTo(7);
    }

    private static long waitingMessages(UUID orderId) {
        return StoreDatabase.as("orders").sql("SELECT count(*) FROM orders.outbox WHERE message_key = ?")
                .param(orderId.toString())
                .query(Long.class)
                .single();
    }

    private static void compose(String... arguments) throws IOException, InterruptedException {
        List<String> command = new ArrayList<>(List.of("docker", "compose"));
        command.addAll(List.of(arguments));
        Process process = new ProcessBuilder(command)
                .directory(StoreDatabase.PROJECT_ROOT.toFile())
                .inheritIO()
                .start();
        assertThat(process.waitFor(2, TimeUnit.MINUTES)).isTrue();
        assertThat(process.exitValue()).isZero();
    }
}
