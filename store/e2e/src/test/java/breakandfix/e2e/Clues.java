package breakandfix.e2e;

import com.jayway.jsonpath.JsonPath;
import java.time.Instant;
import java.util.EnumSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

/** What the monitoring data and the answers of orders show since a given moment. Each failure has its own set of clues. */
record Clues(Set<Clue> seen) {

    enum Clue {
        INVENTORY_QUERIES_ARE_SLOW, INVENTORY_WAITS_FOR_A_LOCK, ANOTHER_SERVICE_WAITS_FOR_A_LOCK, SLOW_QUERY_IS_TRACED,
        INVENTORY_LOST_A_READER, INVENTORY_HAS_NO_FREE_CONNECTION, MISSING_CONNECTION_IS_LOGGED,
        MESSAGES_WAIT_FOR_INVENTORY, MESSAGES_WAIT_FOR_PAYMENTS, MESSAGES_WAIT_FOR_ORDERS,
        PAYMENTS_ARE_FAILING, PAYMENT_PERMISSION_IS_LOGGED, FAILED_PAYMENT_IS_TRACED,
        ORDERS_IS_FAILING, UNREADABLE_MESSAGE_IS_LOGGED,
        PAYMENTS_ARE_SLOW, SLOW_CARD_PROVIDER_IS_TRACED,
        PAYMENTS_DOES_NOT_SEND, PAYMENTS_CHECKS_RARELY,
        ORDERS_CLEANS_MEMORY, ORDERS_ANSWERS_SLOWLY
    }

    static final Map<String, Clues> OF_FAILURE = Map.of(
            "slow-query", of(Clue.INVENTORY_QUERIES_ARE_SLOW, Clue.INVENTORY_WAITS_FOR_A_LOCK, Clue.SLOW_QUERY_IS_TRACED,
                    Clue.MESSAGES_WAIT_FOR_INVENTORY),
            "payment-errors", of(Clue.PAYMENTS_ARE_FAILING, Clue.PAYMENT_PERMISSION_IS_LOGGED, Clue.FAILED_PAYMENT_IS_TRACED,
                    Clue.MESSAGES_WAIT_FOR_PAYMENTS),
            "consumer-stopped", of(Clue.INVENTORY_LOST_A_READER, Clue.MESSAGES_WAIT_FOR_INVENTORY),
            "pool-exhausted", of(Clue.INVENTORY_HAS_NO_FREE_CONNECTION, Clue.MISSING_CONNECTION_IS_LOGGED,
                    Clue.MESSAGES_WAIT_FOR_INVENTORY),
            "bad-message", of(Clue.ORDERS_IS_FAILING, Clue.UNREADABLE_MESSAGE_IS_LOGGED, Clue.MESSAGES_WAIT_FOR_ORDERS),
            "payments-slow", of(Clue.PAYMENTS_ARE_SLOW, Clue.SLOW_CARD_PROVIDER_IS_TRACED, Clue.MESSAGES_WAIT_FOR_PAYMENTS),
            "wrong-setting", of(Clue.PAYMENTS_DOES_NOT_SEND, Clue.PAYMENTS_CHECKS_RARELY),
            "memory-pressure", of(Clue.ORDERS_CLEANS_MEMORY, Clue.ORDERS_ANSWERS_SLOWLY));

    private static Clues of(Clue... clues) {
        return new Clues(EnumSet.copyOf(List.of(clues)));
    }

    static Clues since(Instant start, OrdersApi orders, UUID orderId) {
        Set<Clue> seen = EnumSet.noneOf(Clue.class);
        for (Clue clue : Clue.values()) {
            if (isSeen(clue, start, orders, orderId)) {
                seen.add(clue);
            }
        }
        return new Clues(seen);
    }

    private static boolean isSeen(Clue clue, Instant start, OrdersApi orders, UUID orderId) {
        return switch (clue) {
            case INVENTORY_QUERIES_ARE_SLOW -> p95("jdbc_query_seconds", "inventory") > 1;
            case INVENTORY_WAITS_FOR_A_LOCK ->
                    MonitoringApi.metric("database_sessions_waiting_for_lock{service='inventory'}") > 0;
            case ANOTHER_SERVICE_WAITS_FOR_A_LOCK ->
                    MonitoringApi.metric("sum(database_sessions_waiting_for_lock{service!='inventory'})") > 0;
            case SLOW_QUERY_IS_TRACED ->
                    isTraced("{resource.service.name=\"inventory\" && name=\"query\" && duration>2s}", start);
            case INVENTORY_LOST_A_READER -> MonitoringApi.metric("kafka_consumergroup_members{consumergroup='inventory'}") == 1;
            case INVENTORY_HAS_NO_FREE_CONNECTION -> MonitoringApi.metric("hikaricp_connections_pending{service='inventory'}") > 0
                    && MonitoringApi.metric("hikaricp_connections_active{service='inventory'}") == 10;
            case MISSING_CONNECTION_IS_LOGGED -> isLogged("inventory", "Connection is not available", start);
            case MESSAGES_WAIT_FOR_INVENTORY -> waitingFor("inventory") >= 5;
            case MESSAGES_WAIT_FOR_PAYMENTS -> waitingFor("payments") >= 5;
            case MESSAGES_WAIT_FOR_ORDERS -> waitingFor("orders") >= 5;
            case PAYMENTS_ARE_FAILING -> failures("payments") > 0;
            case PAYMENT_PERMISSION_IS_LOGGED -> isLogged("payments", "permission denied for table payments", start);
            case FAILED_PAYMENT_IS_TRACED -> isTraced(
                    "{resource.service.name=\"payments\" && name=\"stock-reserved process\" && status=error}", start);
            case ORDERS_IS_FAILING -> failures("orders") > 0;
            case UNREADABLE_MESSAGE_IS_LOGGED -> isLogged("orders", "Unexpected end-of-input", start);
            case PAYMENTS_ARE_SLOW -> p95("spring_kafka_listener_seconds", "payments") > 1;
            case SLOW_CARD_PROVIDER_IS_TRACED -> isTraced("{name=\"charge card at main provider\" && duration>2s}", start);
            case PAYMENTS_DOES_NOT_SEND -> MonitoringApi.metric("outbox_waiting{service='payments'}") >= 5;
            case PAYMENTS_CHECKS_RARELY -> MonitoringApi.metric("outbox_check_interval_seconds{service='payments'}") > 10;
            case ORDERS_CLEANS_MEMORY ->
                    MonitoringApi.metric("sum(rate(jvm_gc_pause_seconds_sum{service='orders'}[20s]))") > 0.3;
            case ORDERS_ANSWERS_SLOWLY -> AnswerTime.typical(orders, orderId).compareTo(AnswerTime.SLOW) > 0;
        };
    }

    private static double p95(String metric, String service) {
        return MonitoringApi.metric("histogram_quantile(0.95, sum by (le) (rate(" + metric + "_bucket{service='" + service
                + "'}[20s])))");
    }

    private static double failures(String service) {
        return MonitoringApi.metric("sum(rate(spring_kafka_listener_seconds_count{service='" + service
                + "', error!='none'}[20s]))");
    }

    private static double waitingFor(String service) {
        return MonitoringApi.metric("sum(kafka_consumergroup_lag{consumergroup='" + service + "'})");
    }

    private static boolean isLogged(String service, String text, Instant start) {
        List<Object> found = JsonPath.read(MonitoringApi.queryLogsSince(
                "{service_name=\"" + service + "\"} |= \"" + text + "\"", start), "$.data.result");
        return !found.isEmpty();
    }

    // Tempo uses the start time only to choose which files to search, so older steps have to be left out here.
    private static boolean isTraced(String traceQl, Instant start) {
        List<String> stepTimes = JsonPath.read(MonitoringApi.searchTracesSince(traceQl, start),
                "$.traces[*].spanSets[*].spans[*].startTimeUnixNano");
        return stepTimes.stream().anyMatch(time -> Long.parseLong(time) / 1_000_000 >= start.toEpochMilli());
    }
}
