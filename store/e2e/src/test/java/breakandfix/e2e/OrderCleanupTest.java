package breakandfix.e2e;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Isolated;

@Isolated("Stops payments and counts all orders")
class OrderCleanupTest {

    private final OrdersApi orders = new OrdersApi();

    @BeforeEach
    void startWithoutOrdersFromTheFlow() throws Exception {
        Controls.faults("orders", "stop");
        awaitAllOrdersFinished();
        Controls.faults("orders", "clean");
    }

    @AfterEach
    void stopFlow() throws Exception {
        Controls.faults("orders", "stop");
        Compose.run("up", "--detach", "--wait", "--no-recreate", "payments");
    }

    @Test
    void onlyFinishedOrdersOfTheFlowAreDeletedAndTheirStockIsReturned() throws Exception {
        long ordersBefore = count("orders.orders");
        int stockBefore = availableStock();
        UUID customerOrder = orders.place(UUID.randomUUID().toString(), "keyboard", 2, "test-card").orderId();
        awaitAllOrdersFinished();

        Compose.run("stop", "payments");
        Controls.faults("orders", "start");
        await().atMost(Duration.ofSeconds(20)).until(() -> count("orders.orders") >= ordersBefore + 4);
        Controls.faults("orders", "stop");
        assertThat(Controls.faults("orders", "clean")).startsWith("Deleted 0 ");

        Compose.run("start", "payments");
        awaitAllOrdersFinished();
        await().atMost(Duration.ofSeconds(20)).untilAsserted(() -> {
            Controls.faults("orders", "clean");
            assertThat(count("orders.orders")).isEqualTo(ordersBefore + 1);
        });

        assertThat(orders.get(customerOrder).orderStatus()).isEqualTo("CONFIRMED");
        assertThat(availableStock()).isEqualTo(stockBefore - 2);
    }

    private static void awaitAllOrdersFinished() {
        await().atMost(Duration.ofSeconds(60)).until(() ->
                count("orders.orders WHERE status = 'PENDING'") == 0);
    }

    private static int availableStock() {
        return StoreDatabase.as("inventory")
                .sql("SELECT sum(available) FROM inventory.stock WHERE sku IN ('keyboard', 'mouse', 'monitor')")
                .query(Integer.class)
                .single();
    }

    private static long count(String table) {
        return StoreDatabase.as("orders").sql("SELECT count(*) FROM " + table).query(Long.class).single();
    }
}
