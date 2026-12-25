package breakandfix.e2e;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Isolated;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

/** Approves fixes for a really broken store. The runs are written by the test, so no model is called. */
@Tag("failures")
@Isolated("Breaks the store")
class FixTest {

    private static final DateTimeFormatter RUN_ID = DateTimeFormatter.ofPattern("yyyyMMdd-HHmmss").withZone(ZoneOffset.UTC);
    private static final List<String> FIXES = List.of("end-blocking-sessions", "refresh-stock-statistics",
            "renew-orders-connections", "renew-payments-connections", "restore-payments-permissions",
            "start-inventory-reader");

    private final OrdersApi orders = new OrdersApi();
    private final TestProduct product = TestProduct.withStock(5);

    @AfterEach
    void reset() throws Exception {
        Controls.faults("reset");
    }

    @AfterAll
    static void stopOrders() throws Exception {
        Controls.faults("orders", "stop");
    }

    /** One wrong fix is tried first, so this also shows that a wrong fix leaves the store broken. */
    @ParameterizedTest(name = "{0}")
    @CsvSource({
        "slow-query, renew-orders-connections, end-blocking-sessions",
        "payment-errors, renew-payments-connections, restore-payments-permissions",
        "consumer-stopped, renew-orders-connections, start-inventory-reader",
    })
    void onlyTheRightFixRepairsTheStore(String failure, String wrongFix, String rightFix) throws Exception {
        Controls.faults("start", failure);
        // Long enough for a queue of orders, so that a stuck order cannot finish by luck.
        Thread.sleep(20_000);

        approve(wrongFix);
        UUID stuckOrder = place();
        Thread.sleep(10_000);
        assertThat(orders.get(stuckOrder).orderStatus()).isEqualTo("PENDING");

        approve(rightFix);
        Instant fixed = Instant.now();
        UUID newOrder = place();
        await().atMost(Duration.ofSeconds(60)).untilAsserted(() -> {
            assertThat(orders.get(stuckOrder).orderStatus()).isEqualTo("CONFIRMED");
            assertThat(orders.get(newOrder).orderStatus()).isEqualTo("CONFIRMED");
            assertThat(StoreTotals.pendingOrdersBefore(fixed)).isZero();
        });
        // Still active in the controls, so the fix repaired the store and not the time limit of the failure.
        assertThat(Controls.faults("status")).contains("\"failure\": \"" + failure + "\"");
    }

    @Test
    void everyFixIsHarmlessForAHealthyStore() throws Exception {
        for (String fix : FIXES) {
            approve(fix);
        }
        UUID order = place();
        await().atMost(Duration.ofSeconds(20)).untilAsserted(() ->
                assertThat(orders.get(order).orderStatus()).isEqualTo("CONFIRMED"));
    }

    @Test
    void agentAndApprovalServiceKnowTheSameFixes() throws Exception {
        assertThat(Container.AGENT.run("python", "-c", "from investigator.choices import FIXES; print(*FIXES)"))
                .isEqualTo(String.join(" ", FIXES));
        assertThat(Container.FIXES.run("python", "-c", "from fixes.actions import ACTIONS; print(*ACTIONS)"))
                .isEqualTo(String.join(" ", FIXES));
    }

    private UUID place() throws Exception {
        return orders.place(UUID.randomUUID().toString(), product.sku(), 1, "test-card").orderId();
    }

    private static void approve(String fix) throws Exception {
        // Run ids have a resolution of one second.
        Thread.sleep(1000);
        Instant now = Instant.now();
        String run = RUN_ID.format(now);
        Container.AGENT.run("python", "-c", "import json, sys, time; json.dump({'status': 'waiting-for-approval', "
                + "'answered_at': time.time(), 'answer': {'fix': sys.argv[2]}}, open(f'/runs/{sys.argv[1]}.json', 'w'))",
                run, fix);
        try {
            Container.FIXES.run("approve", run, "--script");
        } finally {
            Container.AGENT.run("rm", "/runs/" + run + ".json");
            Container.FIXES.run("rm", "/decisions/" + run + ".json");
        }
    }
}
