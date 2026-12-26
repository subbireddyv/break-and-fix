package breakandfix.e2e;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.UUID;
import java.util.stream.Stream;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.RepeatedTest;
import org.junit.jupiter.api.RepetitionInfo;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Isolated;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;

/** Approves fixes for a really broken store. The runs are written by the test, so no model is called. */
@Tag("failures")
@Isolated("Breaks the store")
class FixTest {

    private static final DateTimeFormatter RUN_ID = DateTimeFormatter.ofPattern("yyyyMMdd-HHmmss").withZone(ZoneOffset.UTC);
    private static final List<String> FIXES = List.of("end-blocking-sessions", "refresh-stock-statistics",
            "renew-inventory-connections", "renew-orders-connections", "renew-payments-connections",
            "reset-service-settings", "restart-orders", "restore-payments-permissions", "skip-unreadable-message",
            "start-inventory-reader", "use-backup-card-provider");
    private static final Map<String, String> RIGHT_FIX = new TreeMap<>(Map.of(
            "slow-query", "end-blocking-sessions",
            "payment-errors", "restore-payments-permissions",
            "consumer-stopped", "start-inventory-reader",
            "pool-exhausted", "renew-inventory-connections",
            "bad-message", "skip-unreadable-message",
            "payments-slow", "use-backup-card-provider",
            "wrong-setting", "reset-service-settings",
            "memory-pressure", "restart-orders"));

    private final OrdersApi orders = new OrdersApi();
    private final TestProduct product = TestProduct.withStock(10_000);

    @AfterEach
    void reset() throws Exception {
        Controls.faults("reset");
    }

    @AfterAll
    static void stopOrders() throws Exception {
        Controls.faults("orders", "stop");
    }

    static Stream<String> failures() {
        String wanted = System.getProperty("failure", "");
        return RIGHT_FIX.keySet().stream()
                .filter(failure -> wanted.isEmpty() || List.of(wanted.split(",")).contains(failure));
    }

    /** All other fixes are tried first, so this also shows that none of them repairs the failure. */
    @ParameterizedTest
    @MethodSource("failures")
    void onlyTheRightFixRepairsTheStoreAndItStaysRepaired(String failure) throws Exception {
        Controls.faults("start", failure);
        // Long enough for a queue of orders, so that a stuck order cannot finish by luck.
        Thread.sleep(15_000);

        for (String fix : FIXES) {
            if (!fix.equals(RIGHT_FIX.get(failure))) {
                approve(fix);
                Thread.sleep(1000);
                // After a restart, orders first has to come back and to meet the unreadable message again.
                await(fix).atMost(Duration.ofSeconds(60)).ignoreExceptions().until(() ->
                        orders.get(place()).status() == 200 && causeIsPresent());
            }
        }
        await().atMost(Duration.ofSeconds(30)).ignoreExceptions().until(() -> orders.get(place()).status() == 200);
        assertThat(causeIsPresent()).isTrue();

        approve(RIGHT_FIX.get(failure));
        Instant fixed = Instant.now();
        await().atMost(Duration.ofSeconds(60)).ignoreExceptions().untilAsserted(() -> {
            assertThat(causeIsPresent()).isFalse();
            assertThat(isConfirmedWithinSeconds(5)).isTrue();
            assertThat(StoreTotals.pendingOrdersBefore(fixed)).isZero();
        });
        System.out.printf("%s: repaired after %d s%n", failure, Duration.between(fixed, Instant.now()).toSeconds());

        Instant watchedUntil = Instant.now().plusSeconds(30);
        while (Instant.now().isBefore(watchedUntil)) {
            assertThat(causeIsPresent()).isFalse();
            assertThat(isConfirmedWithinSeconds(5)).isTrue();
        }
        // Still active in the controls, so the fix repaired the store and not the time limit of the failure.
        assertThat(Controls.faults("status")).contains("\"failure\": \"" + failure + "\"");
    }

    /** Also while its memory is almost full, which is when this fix is needed. */
    @RepeatedTest(5)
    void ordersAlwaysComesBackAfterARestart(RepetitionInfo repetition) throws Exception {
        if (repetition.getCurrentRepetition() > 3) {
            Controls.faults("start", "memory-pressure");
            Thread.sleep(10_000);
        }
        String before = startedAt();

        approve("restart-orders");
        Instant asked = Instant.now();
        await().atMost(Duration.ofSeconds(60)).pollInterval(Duration.ofSeconds(1)).ignoreExceptions().until(() ->
                !startedAt().equals(before) && isConfirmedWithinSeconds(5));
        System.out.printf("Orders came back after %d s%n", Duration.between(asked, Instant.now()).toSeconds());
        await().atMost(MonitoringApi.FRESHNESS).untilAsserted(() ->
                assertThat(MonitoringApi.metric("kafka_consumergroup_members{consumergroup='orders'}")).isEqualTo(3));
    }

    @Test
    void everyFixIsHarmlessForAHealthyStore() throws Exception {
        for (String fix : FIXES) {
            approve(fix);
            await(fix).atMost(Duration.ofSeconds(60)).ignoreExceptions().until(() -> isConfirmedWithinSeconds(5));
        }
    }

    @Test
    void agentAndApprovalServiceKnowTheSameFixes() throws Exception {
        assertThat(Container.AGENT.run("python", "-c", "from investigator.choices import FIXES; print(*FIXES)"))
                .isEqualTo(String.join(" ", FIXES));
        assertThat(Container.FIXES.run("python", "-c", "from fixes.actions import ACTIONS; print(*ACTIONS)"))
                .isEqualTo(String.join(" ", FIXES));
    }

    private static boolean causeIsPresent() throws Exception {
        return Controls.faults("check").contains("true");
    }

    private static String startedAt() throws Exception {
        String container = Container.docker("compose", "ps", "--quiet", "orders").output();
        return Container.docker("inspect", "--format", "{{.State.StartedAt}}", container).output();
    }

    private boolean isConfirmedWithinSeconds(int seconds) throws Exception {
        UUID order = place();
        Instant giveUp = Instant.now().plusSeconds(seconds);
        while (Instant.now().isBefore(giveUp)) {
            if (orders.get(order).orderStatus().equals("CONFIRMED")) {
                return true;
            }
            Thread.sleep(200);
        }
        return false;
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
