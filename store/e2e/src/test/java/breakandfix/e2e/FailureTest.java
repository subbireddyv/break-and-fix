package breakandfix.e2e;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import com.jayway.jsonpath.JsonPath;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import java.util.stream.IntStream;
import java.util.stream.Stream;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Isolated;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

/** Breaks and repairs the running store. Every start first waits for a minute of normal orders. */
@Tag("failures")
@Isolated("Breaks the store")
class FailureTest {

    private static final Duration CLUES_WITHIN = Duration.ofSeconds(60);
    private static final Duration RECOVERY_WITHIN = Duration.ofSeconds(60);
    private static final String[] FAILURES = {"slow-query", "payment-errors", "consumer-stopped", "pool-exhausted",
        "bad-message", "payments-slow", "wrong-setting", "memory-pressure"};
    private static final int ROUNDS = 3;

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

    /** All failures, or only those named in -Dfailure=..., so that a part of the tests can run alone. */
    static Stream<String> failures() {
        String wanted = System.getProperty("failure", "");
        return Stream.of(FAILURES).filter(failure -> wanted.isEmpty() || List.of(wanted.split(",")).contains(failure));
    }

    static Stream<Arguments> failuresAndRounds() {
        return IntStream.rangeClosed(1, ROUNDS).boxed()
                .flatMap(round -> failures().map(failure -> Arguments.of(failure, round)));
    }

    @ParameterizedTest(name = "{0}, round {1}")
    @MethodSource("failuresAndRounds")
    void failureShowsItsOwnCluesAndTheStoreRecovers(String failure, int round) throws Exception {
        List<Long> stockBefore = StoreTotals.unitsPerProduct();
        UUID earlierOrder = orders.place(UUID.randomUUID().toString(), product.sku(), 1, "test-card").orderId();
        Duration answerBefore = AnswerTime.typical(orders, earlierOrder);
        assertThat(answerBefore).isLessThan(AnswerTime.SLOW);
        Controls.faults("start", failure);
        Instant started = Instant.now();

        await().atMost(CLUES_WITHIN).pollInterval(Duration.ofSeconds(1)).ignoreExceptions().untilAsserted(() ->
                assertThat(Clues.since(started, orders, earlierOrder)).isEqualTo(Clues.OF_FAILURE.get(failure)));
        System.out.printf("%s, round %d: clues after %d s%n",
                failure, round, Duration.between(started, Instant.now()).toSeconds());
        Duration answerDuring = AnswerTime.typical(orders, earlierOrder);

        TestTrace trace = TestTrace.create();
        UUID stuckOrder = orders.place(UUID.randomUUID().toString(), product.sku(), 1, "test-card", trace).orderId();
        // Several times longer than a normal order needs.
        Thread.sleep(3000);
        // Orders that is short of memory finishes its work, only later than usual.
        if (!failure.equals("memory-pressure")) {
            assertThat(orders.get(stuckOrder).orderStatus()).isEqualTo("PENDING");
        }
        if (failure.equals("consumer-stopped")) {
            await().atMost(MonitoringApi.FRESHNESS).untilAsserted(() -> assertThat(trace.steps())
                    .contains("orders: order-placed send").allMatch(step -> step.startsWith("orders: ")));
        }
        assertAllServicesAreHealthy();
        assertAnotherFailureIsRefused();
        assertCauseIsNotRevealed(started, stuckOrder);

        Controls.faults("reset");
        Instant reset = Instant.now();
        UUID newOrder = orders.place(UUID.randomUUID().toString(), product.sku(), 1, "test-card").orderId();
        await().atMost(RECOVERY_WITHIN).untilAsserted(() -> {
            assertThat(orders.get(stuckOrder).orderStatus()).isEqualTo("CONFIRMED");
            assertThat(orders.get(newOrder).orderStatus()).isEqualTo("CONFIRMED");
            assertThat(StoreTotals.pendingOrdersBefore(reset)).isZero();
        });
        System.out.printf("%s, round %d: recovered after %d s%n",
                failure, round, Duration.between(reset, Instant.now()).toSeconds());
        Duration answerAfter = AnswerTime.typical(orders, earlierOrder);
        System.out.printf("%s, round %d: orders answered in %d ms before, %d ms during and %d ms after the failure%n",
                failure, round, answerBefore.toMillis(), answerDuring.toMillis(), answerAfter.toMillis());
        assertThat(answerAfter).isLessThan(AnswerTime.SLOW);
        assertThat(StoreTotals.unitsPerProduct()).isEqualTo(stockBefore);
        assertThat(StoreTotals.ordersWithWrongPayment(started, reset)).isEmpty();
        assertThat(Controls.faults("status")).contains("\"failure\": null", "\"orders\": \"running\"");
    }

    @ParameterizedTest
    @MethodSource("failures")
    void failureEndsByItselfAfterItsTimeLimit(String failure) throws Exception {
        Controls.faults("start", failure, "--seconds", "15");
        UUID stuckOrder = orders.place(UUID.randomUUID().toString(), product.sku(), 1, "test-card").orderId();

        awaitNoFailure();
        await().atMost(RECOVERY_WITHIN).untilAsserted(() ->
                assertThat(orders.get(stuckOrder).orderStatus()).isEqualTo("CONFIRMED"));
    }

    @ParameterizedTest
    @MethodSource("failures")
    void failureEndsWhenTheProgramThatStartedItCrashes(String failure) throws Exception {
        Controls.faults("start", failure);
        UUID stuckOrder = orders.place(UUID.randomUUID().toString(), product.sku(), 1, "test-card").orderId();

        Compose.run("exec", "-T", "controls", "sh", "-c",
                "for p in /proc/[0-9]*; do grep -q controls.daemon $p/cmdline && [ ${p#/proc/} != 1 ] "
                        + "&& [ ${p#/proc/} != $$ ] && kill -9 ${p#/proc/}; done; true");

        awaitNoFailure();
        await().atMost(RECOVERY_WITHIN).untilAsserted(() ->
                assertThat(orders.get(stuckOrder).orderStatus()).isEqualTo("CONFIRMED"));
    }

    @Test
    void failureWaitsForAMinuteOfNormalOrders() throws Exception {
        Controls.faults("orders", "stop");
        Thread.sleep(2000);
        Instant asked = Instant.now();

        Controls.faults("start", "consumer-stopped");

        assertThat(Duration.between(asked, Instant.now())).isGreaterThanOrEqualTo(Duration.ofSeconds(60));
    }

    private static void awaitNoFailure() {
        await().atMost(Duration.ofSeconds(40)).pollInterval(Duration.ofSeconds(1)).ignoreExceptions().untilAsserted(() ->
                assertThat(Controls.faults("status")).contains("\"failure\": null"));
    }

    private static void assertAllServicesAreHealthy() {
        assertThat(MonitoringApi.metric("sum(up{job='store'})")).isEqualTo(3);
    }

    private static void assertAnotherFailureIsRefused() throws Exception {
        for (String failure : FAILURES) {
            Container.Result result = Controls.tryFaults("start", failure);
            assertThat(result.exitValue()).isNotZero();
            assertThat(result.output()).contains("already active");
        }
    }

    private void assertCauseIsNotRevealed(Instant started, UUID orderId) {
        String logs = MonitoringApi.queryLogsSince("{service_name=~\".+\"}", started);
        String metrics = MonitoringApi.queryMetrics("{__name__=~\".+\"}");
        List<String> traceIds = JsonPath.read(MonitoringApi.searchTracesSince("{}", started), "$.traces[*].traceID");
        String traces = String.join("\n", traceIds.stream().map(MonitoringApi::trace).toList());
        assertThat(traceIds).isNotEmpty();

        for (String evidence : List.of(logs, metrics, traces, orders.get(orderId).body())) {
            assertThat(evidence.toLowerCase()).doesNotContain(
                    "slow-query", "slow query", "payment-errors", "consumer-stopped", "consumer stopped",
                    "leavegroup", "kafka_container_stop", "actuator/", "/controls", "injected", "pool-exhausted",
                    "bad-message", "payments-slow", "wrong-setting", "memory-pressure", "pg_sleep");
        }
    }
}
